"""把 SystemIR 编译为后端模型，并从 artifact 恢复后端模型。

编译分为三个持久阶段，各阶段的归属互不重叠：Rust 先把 `PyIrBuilder`
编译成 `PyCompiledPlan`，Python 再把它降级为 `GeneratedModule`。
`Compiler` 只负责这条状态机与缓存策略：它不解析清单、不计算校验和、
不推断依赖路径，这些交给内部 artifact 存储并返回校验过的 Artifact；
存储侧也不调用 Rust 或后端。该边界把持久化 I/O 与数值代码生成分开，
让热编译能够跳过前后两个阶段。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from time import perf_counter
from typing import Any, Generic, TypeVar, cast, overload

from ._core import PyCompiledPlan, PyCompiler, PyIrBuilder
from .artifact_store import (
    BackendArtifactSpec,
    _ArtifactStore,
)
from .artifacts import ArtifactCachePolicy, ArtifactFile
from .backend_spec import Backend
from .basic import SO3Integrator
from .payloads import PAYLOADS
from .progress import (
    CompilationEventStatus,
    CompilationVerbosity,
    _CompilationReporter,
)
from .runtime import CompiledModel
from .runtime.backend import CasadiArray
from .runtime.model import render_layout_markdown

ArrayT = TypeVar("ArrayT")
"""编译期后端数组类型变量。"""
LoadArrayT = TypeVar("LoadArrayT")
"""恢复 artifact 时由后端对象推断的数组类型变量。"""


def _default_backend() -> Backend[Any]:
    # 保持惰性导入，使 import fly_ruler_core 不会仅仅为了
    # 构造默认 CompilerSpec 就初始化可选的 JAX 或 CasADi 包。
    from . import backends

    return backends.numpy


@dataclass
class CompilerSpec(Generic[ArrayT]):
    """与后端无关的 SystemIR 编译设置。

    Args:
        backend: 目标后端对象，默认 `backends.numpy`。
        integrator: 连续系统积分方法，默认 None 表示使用 "euler"。
        so3_integrator: SO(3) 流形积分方式，默认 "rkmk"，可改 "projected"。
        dt: 离散化步长（秒），默认 0.01。
        artifact_dir: artifact 缓存根目录，默认 `build/flyruler`。
        cache_policy: 缓存策略，默认 "reuse"，可改 "rebuild"/"readonly"/"off"。
        verbosity: 编译报告详细程度，默认 "quiet"。
        color: 报告是否启用彩色输出，默认 True。

    Note:
        字段取值由 `Compiler` 在构造时校验。
    """

    backend: Backend[ArrayT] = field(default_factory=_default_backend)
    """目标后端对象，默认惰性构造的 `backends.numpy`。"""
    integrator: str | None = None
    """连续系统积分方法，默认 None。"""
    so3_integrator: SO3Integrator = "rkmk"
    """SO(3) 流形积分方式，默认 "rkmk"。"""
    dt: float = 0.01
    """离散化步长（秒），默认 0.01。"""
    artifact_dir: Path = field(default_factory=lambda: Path("build/flyruler"))
    """artifact 缓存根目录，默认 `build/flyruler`。"""
    cache_policy: ArtifactCachePolicy = "reuse"
    """缓存策略，默认 "reuse"。"""
    verbosity: CompilationVerbosity = "quiet"
    """编译报告详细程度，默认 "quiet"。"""
    color: bool = True
    """报告是否启用彩色输出，默认 True。"""


class Compiler(Generic[ArrayT]):
    """把单个 Rust 构建器编译为按路径索引的运行时模型。"""

    def __init__(self, spec: CompilerSpec[ArrayT] | None = None):
        """创建编译器并校验配置。

        Args:
            spec: 编译设置，默认 None 表示使用 `CompilerSpec()`。

        Raises:
            TypeError: backend 不是 `Backend` 实例，或 color 不是 bool。
            ValueError: so3_integrator、cache_policy 或 verbosity 取值非法。
        """
        self.spec: CompilerSpec[ArrayT] = spec or CompilerSpec()
        """当前编译设置。"""
        if not isinstance(self.spec.backend, Backend):
            raise TypeError(
                "CompilerSpec.backend must be a backend object such as "
                "fr.backends.numpy, fr.backends.casadi, or fr.backends.jax."
            )
        if self.spec.so3_integrator not in ("rkmk", "projected"):
            raise ValueError(
                "CompilerSpec.so3_integrator must be 'rkmk' or 'projected', "
                f"got {self.spec.so3_integrator!r}."
            )
        if self.spec.cache_policy not in ("reuse", "rebuild", "readonly", "off"):
            raise ValueError(
                "CompilerSpec.cache_policy must be 'reuse', 'rebuild', "
                f"'readonly', or 'off', got {self.spec.cache_policy!r}."
            )
        if self.spec.verbosity not in ("quiet", "summary", "detailed", "debug"):
            raise ValueError(
                "CompilerSpec.verbosity must be 'quiet', 'summary', 'detailed', "
                f"or 'debug', got {self.spec.verbosity!r}."
            )
        if not isinstance(self.spec.color, bool):
            raise TypeError("CompilerSpec.color must be a bool.")

    def compile(self, source: PyIrBuilder) -> CompiledModel[ArrayT]:
        """编译 `source`，或恢复完全匹配的后端 artifact。

        Args:
            source: 待编译的 SystemIR 构建器。

        Returns:
            可直接求值的编译模型，其 compilation_report 记录各阶段耗时。

        Raises:
            ValueError: Rust 诊断含错误，导致编译计划不可用。
            FileNotFoundError: cache_policy 为 "readonly" 且缓存未命中。
        """
        integrator = self.spec.integrator or "euler"
        reporter = _CompilationReporter(
            "compile",
            source.name,
            self.spec.backend.name,
            self.spec.verbosity,
            self.spec.color,
        )
        if self.spec.cache_policy == "off":
            started = perf_counter()
            plan = PyCompiler.compile_from_builder(source)
            reporter.event(
                "rust",
                "completed",
                elapsed_seconds=perf_counter() - started,
                details={"blocks": len(plan.block_programs)},
            )
            self._report_diagnostics(plan, reporter)
            if plan.has_errors:
                raise ValueError(self._format_compiler_diagnostics(plan))
            started = perf_counter()
            module = self.spec.backend.create_codegen().compile(
                plan,
                dt=self.spec.dt,
                integrator=integrator,
                so3_integrator=self.spec.so3_integrator,
            )
            reporter.event(
                "backend",
                "completed",
                elapsed_seconds=perf_counter() - started,
                details={"source_bytes": len(module.source_code.encode())},
            )
            model = CompiledModel(module, plan, self.spec.backend, self.spec.dt)
            model.compilation_report = reporter.finish(
                details={
                    "x": model.n_x,
                    "xdot": model.n_xdot,
                    "xd": model.n_xd,
                    "u": model.n_u,
                    "p": model.n_p,
                    "y": model.n_y,
                    "e": model.n_e,
                    "cache": "off",
                }
            )
            return model

        # 内容键可在 Rust 接触模型之前，由声明元数据与 payload
        # 校验和推出。因此后端完全命中时可省去 Rust 编译
        # 与 Python 结构 lowering。
        store = _ArtifactStore(self.spec.artifact_dir)
        artifact_spec = BackendArtifactSpec(
            self.spec.backend.name,
            self.spec.dt,
            integrator,
            self.spec.so3_integrator,
        )
        started = perf_counter()
        location = store.locate_backend(source, artifact_spec)
        reporter.event(
            "identity",
            "completed",
            elapsed_seconds=perf_counter() - started,
            details={
                "system_key": location.system_key[:12],
                "backend_key": location.backend_key[:12],
            },
            level="debug",
        )
        if (
            self.spec.cache_policy in ("reuse", "readonly")
            and location.manifest_path.is_file()
        ):
            reporter.event(
                "backend",
                "cache_hit",
                message=str(location.backend_dir),
                level="summary",
            )
            started = perf_counter()
            model = self.load_artifact(
                location.manifest_path,
                backend=self.spec.backend,
            )
            reporter.event(
                "restore",
                "completed",
                elapsed_seconds=perf_counter() - started,
                details={"files": len(model.artifact.files) if model.artifact else 0},
            )
            model.compilation_report = reporter.finish(
                details={
                    "x": model.n_x,
                    "xdot": model.n_xdot,
                    "xd": model.n_xd,
                    "u": model.n_u,
                    "p": model.n_p,
                    "y": model.n_y,
                    "e": model.n_e,
                    "cache": "hit",
                }
            )
            return model
        reporter.event(
            "backend",
            "cache_miss",
            message=str(location.backend_dir),
            level="summary",
        )
        if self.spec.cache_policy == "readonly":
            reporter.event(
                "backend",
                "failed",
                message="readonly cache miss",
                level="summary",
            )
            raise FileNotFoundError(
                f"FlyRuler readonly artifact cache miss: {location.manifest_path}"
            )

        # plan-key 锁同时覆盖 plan 与后端的发布。其他进程在获取锁后
        # 会重新检查后端 manifest，因此只有一个进程
        # 执行代价高昂的冷 lowering。
        reporter.event(
            "lock",
            "waiting",
            message=str(location.lock_path),
            level="debug",
        )
        started = perf_counter()
        with store.lock(location.lock_path):
            reporter.event(
                "lock",
                "completed",
                elapsed_seconds=perf_counter() - started,
                level="detailed",
            )
            if self.spec.cache_policy == "reuse" and location.manifest_path.is_file():
                reporter.event(
                    "backend",
                    "cache_hit",
                    message="published by another process",
                    level="summary",
                )
                started = perf_counter()
                model = self.load_artifact(
                    location.manifest_path,
                    backend=self.spec.backend,
                )
                reporter.event(
                    "restore",
                    "completed",
                    elapsed_seconds=perf_counter() - started,
                )
                model.compilation_report = reporter.finish(
                    details={
                        "x": model.n_x,
                        "xdot": model.n_xdot,
                        "xd": model.n_xd,
                        "u": model.n_u,
                        "p": model.n_p,
                        "y": model.n_y,
                        "e": model.n_e,
                        "cache": "hit",
                    }
                )
                return model
            started = perf_counter()
            cached_plan = (
                store.load_plan(location) if self.spec.cache_policy == "reuse" else None
            )
            reporter.event(
                "plan",
                "cache_hit" if cached_plan is not None else "cache_miss",
                elapsed_seconds=perf_counter() - started,
                level="detailed",
            )
            if cached_plan is None:
                started = perf_counter()
                plan = PyCompiler.compile_from_builder(source)
                reporter.event(
                    "rust",
                    "completed",
                    elapsed_seconds=perf_counter() - started,
                    details={"blocks": len(plan.block_programs)},
                )
                self._report_diagnostics(plan, reporter)
                if plan.has_errors:
                    raise ValueError(self._format_compiler_diagnostics(plan))
            else:
                plan = cached_plan

            started = perf_counter()
            module = self.spec.backend.create_codegen().compile(
                plan,
                dt=self.spec.dt,
                integrator=integrator,
                so3_integrator=self.spec.so3_integrator,
            )
            reporter.event(
                "backend",
                "completed",
                elapsed_seconds=perf_counter() - started,
                details={"source_bytes": len(module.source_code.encode())},
            )
            model = CompiledModel(module, plan, self.spec.backend, self.spec.dt)
            layout_path = (
                location.backend_dir / f"generated_{self.spec.backend.name}_layout.md"
            )
            store.write_bytes(
                layout_path, render_layout_markdown(model).encode("utf-8")
            )
            if self.spec.backend.name == "casadi":
                from .codegen.casadi.functions import persist_casadi_functions

                started = perf_counter()
                persist_casadi_functions(
                    cast(CompiledModel[CasadiArray], model), location.backend_dir
                )
                reporter.event(
                    "casadi",
                    "completed",
                    elapsed_seconds=perf_counter() - started,
                    message="continuous/constrain/discrete functions",
                )
            started = perf_counter()
            model.artifact = store.publish_backend(
                source=source,
                plan=plan,
                plan_bytes=bytes(plan.to_artifact_bytes()),
                module=module,
                location=location,
                spec=artifact_spec,
            )
            reporter.event(
                "artifact",
                "completed",
                elapsed_seconds=perf_counter() - started,
                message=str(model.artifact.path),
                details={"files": len(model.artifact.files)},
            )
            model.compilation_report = reporter.finish(
                details={
                    "x": model.n_x,
                    "xdot": model.n_xdot,
                    "xd": model.n_xd,
                    "u": model.n_u,
                    "p": model.n_p,
                    "y": model.n_y,
                    "e": model.n_e,
                    "cache": "miss",
                }
            )
            return model

    @staticmethod
    @overload
    def load_artifact(
        path: str | Path,
        *,
        backend: Backend[LoadArrayT],
    ) -> CompiledModel[LoadArrayT]:
        """按指定后端恢复 artifact 为编译模型。

        Args:
            path: artifact 清单路径。
            backend: 用于恢复的后端对象。

        Returns:
            恢复出的编译模型。
        """
        ...

    @staticmethod
    @overload
    def load_artifact(
        path: str | Path,
        *,
        backend: None = None,
    ) -> CompiledModel[object]:
        """不指定后端，按 artifact 元数据推断后端并恢复模型。

        Args:
            path: artifact 清单路径。
            backend: 恒为 None，表示按元数据推断，默认 None。

        Returns:
            恢复出的编译模型。
        """
        ...

    @staticmethod
    def load_artifact(
        path: str | Path,
        *,
        backend: Backend[Any] | None = None,
    ) -> CompiledModel[Any]:
        """从递归校验过的 artifact 恢复后端模型。

        Args:
            path: artifact 清单路径。
            backend: 用于恢复的后端对象，默认 None 表示按元数据推断。

        Returns:
            恢复出的编译模型，携带已打开的 artifact。

        Raises:
            ValueError: 元数据缺少 backend 或数值 dt，或后端名不匹配。
        """
        artifact = _ArtifactStore(Path(path).resolve().parent).open(
            path, expected_kind="backend"
        )
        backend_name = artifact.metadata.get("backend")
        if not isinstance(backend_name, str):
            raise ValueError(f"Backend artifact has no backend metadata: {path}")
        if backend is None:
            from . import backends

            known: dict[str, Backend[Any]] = {
                "numpy": backends.numpy,
                "casadi": backends.casadi,
                "jax": backends.jax,
            }
            if backend_name not in known:
                raise ValueError(
                    f"Artifact uses custom backend {backend_name!r}; pass its "
                    "Backend object to Compiler.load_artifact(..., backend=...)."
                )
            backend = known[backend_name]
        if backend.name != backend_name:
            raise ValueError(
                f"Artifact backend is {backend_name!r}, got {backend.name!r}."
            )

        # 存储与 payload 的所有权在执行源码之前恢复。
        # 这样生成的模块即使在全新的 Python 进程中，
        # 也能看到与冷编译相同的 defaults/resources。
        plan = PyCompiledPlan.from_artifact_bytes(
            artifact.file(ArtifactFile.COMPILED_PLAN).read_bytes()
        )
        if ArtifactFile.ASSETS in artifact.files:
            PAYLOADS.load(artifact.file(ArtifactFile.ASSETS))
        source_code = artifact.file(ArtifactFile.BACKEND_SOURCE).read_text(
            encoding="utf-8"
        )
        module = backend.create_codegen().restore(plan, source_code)
        dt = artifact.metadata.get("dt")
        if not isinstance(dt, int | float):
            raise ValueError(f"Backend artifact has no numeric dt metadata: {path}")
        return CompiledModel(module, plan, backend, float(dt), artifact)

    @staticmethod
    def _format_compiler_diagnostics(plan: PyCompiledPlan) -> str:
        diagnostics = [diag for diag in plan.diagnostics_list if diag.level == "error"]
        if not diagnostics:
            return "FlyRuler compilation failed with unknown diagnostics."
        lines = ["FlyRuler compilation failed:"]
        for index, diag in enumerate(diagnostics, start=1):
            lines.extend(("", f"error[{index}]: {diag.message}"))
            if diag.code:
                lines.append(f"  code: {diag.code}")
            if diag.location:
                lines.append(f"  location: {diag.location}")
            if diag.help:
                lines.append(f"  help: {diag.help}")
        return "\n".join(lines)

    @staticmethod
    def _report_diagnostics(
        plan: PyCompiledPlan, reporter: _CompilationReporter
    ) -> None:
        """Expose Rust diagnostics without coupling Rust to terminal I/O."""
        for diagnostic in plan.diagnostics_list:
            status: CompilationEventStatus = (
                "failed" if diagnostic.level == "error" else "warning"
            )
            details: dict[str, str | int | float | bool] = {}
            if diagnostic.code:
                details["code"] = diagnostic.code
            if diagnostic.location:
                details["location"] = diagnostic.location
            reporter.event(
                "diagnostic",
                status,
                message=diagnostic.message,
                details=details,
                level="summary",
            )


__all__ = [
    "CompilerSpec",
    "Compiler",
]
