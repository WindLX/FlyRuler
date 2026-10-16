"""FlyRuler 各编译阶段的内部内容寻址存储。

编译器与 CasADi 第二阶段代码生成执行不同的计算，但持久化归属不能在两者
之间重复。本模块是键、锁、原子文件发布、清单、校验和验证与依赖加载的
唯一边界，阶段顺序为 system -> plan -> backend -> native/project。

每份 artifact 清单使用 schema v5，除 schema 版本外只含 `kind`、`key`、
`metadata`、`dependencies` 与 `files`；按 kind 区分的配置放在
`metadata` 下。清单最后写入，因此它的存在意味着所有引用文件都已完整，
缓存读者不会看到只生成了一半的目录。

`_ArtifactStore` 属于基础设施而非公开 API；用户拿到的是已通过递归校验
和依赖验证的不可变 `Artifact`。
"""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import os
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import TypeVar, cast

from filelock import FileLock

from .. import _core
from .._core import PyCompiledPlan, PyIrBuilder
from ..artifacts import Artifact, ArtifactFile, ArtifactKind
from ..basic import SO3Integrator
from ..casadi_options import CasadiOptions
from ..codegen.casadi.blocks import BlockDecision
from ..ops import _fingerprint
from ..payloads import PAYLOADS

SCHEMA_VERSION = 5
"""artifact 清单的 schema 版本。"""
PLAN_SCHEMA_VERSION = 9
"""编译计划 artifact 的 schema 版本。"""
ArrayT = TypeVar("ArrayT")
"""后端数组类型变量。"""


@dataclass(frozen=True)
class ProgramArtifactSpec:
    """后端 artifact 的内容键输入。

    Args:
        backend: 后端名称，如 "numpy"、"jax"、"casadi"。
        dt: 离散化步长（秒）。
        integrator: 连续系统积分方法。
        so3_integrator: SO(3) 流形积分方式。
    """

    backend: str
    """后端名称。"""
    dt: float
    """离散化步长（秒）。"""
    integrator: str
    """连续系统积分方法。"""
    so3_integrator: SO3Integrator
    """SO(3) 流形积分方式。"""
    prune_unused: bool = True
    """FlyRuler 依赖裁切策略。"""
    backend_options: dict[str, str] = field(default_factory=dict)
    """模型级设备与精度等后端配置。"""
    casadi: CasadiOptions = field(default_factory=CasadiOptions)


@dataclass(frozen=True)
class ProgramArtifactLocation:
    """前三个编译阶段由内容派生出的目录。

    Args:
        root: artifact 缓存根目录。
        system_key: 系统 IR 的内容键。
        plan_key: 编译计划的内容键。
        backend_key: 后端产物的内容键。
        system_dir: 系统阶段的目录。
        plan_dir: 计划阶段的目录。
        backend_dir: 后端阶段的目录。
        system_ir: 本次定位使用的规范 IR，供 inspection 复用。
    """

    root: Path
    """artifact 缓存根目录。"""
    system_key: str
    """系统 IR 的内容键。"""
    plan_key: str
    """编译计划的内容键。"""
    program_key: str
    """后端产物的内容键。"""
    system_dir: Path
    """系统阶段目录。"""
    plan_dir: Path
    """计划阶段目录。"""
    program_dir: Path
    """后端阶段目录。"""
    system_ir: dict[str, object]
    """本次定位使用的规范 IR；不跨 compile 调用缓存。"""

    @property
    def manifest_path(self) -> Path:
        """返回后端清单路径。

        Returns:
            后端目录下的 `manifest.json`。
        """
        return self.program_dir / "manifest.json"

    @property
    def lock_path(self) -> Path:
        """返回计划级锁文件路径。

        Returns:
            计划目录同级、以计划键命名的锁文件路径。
        """
        return self.plan_dir.parent / f".{self.plan_key}.lock"


class _ArtifactStore:
    """在某个缓存根目录下校验并发布不可变 artifact。

    该实现刻意保持具体：Compiler 与代码生成调用同一小组操作，而不是继承
    存储协议，也不在各目标模块里重复实现清单逻辑。
    """

    def __init__(self, root: str | Path) -> None:
        """创建绑定到缓存根目录的存储。

        Args:
            root: 缓存根目录。
        """
        self.root = Path(root).resolve()
        """解析后的绝对缓存根目录。"""

    def content_key(
        self, value: object, fingerprint_paths: tuple[Path, ...] = ()
    ) -> str:
        """先哈希规范配置，再哈希实现文件的精确内容。

        Args:
            value: 可 JSON 序列化的配置值。
            fingerprint_paths: 参与指纹的文件路径，默认空元组。

        Returns:
            十六进制 sha256 内容键。
        """
        encoded = json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode()
        digest = hashlib.sha256(encoded)
        for path in sorted(fingerprint_paths):
            digest.update(path.as_posix().encode())
            digest.update(path.read_bytes())
        return digest.hexdigest()

    def lock(self, path: Path) -> FileLock:
        """返回保护某个内容键的跨进程锁。

        Args:
            path: 锁文件路径。

        Returns:
            尚未获取的文件锁对象。
        """
        path.parent.mkdir(parents=True, exist_ok=True)
        return FileLock(str(path))

    def write_bytes(self, path: Path, data: bytes) -> None:
        """原子替换文件，不暴露写了一半的缓存项。

        Args:
            path: 目标文件路径。
            data: 写入的字节内容。
        """
        path.parent.mkdir(parents=True, exist_ok=True)
        staging = path.with_name(f".{path.name}.{os.getpid()}.tmp")
        staging.write_bytes(data)
        staging.replace(path)

    def write_json(self, path: Path, value: object) -> None:
        """把值以 UTF-8 JSON 原子写入文件。

        Args:
            path: 目标文件路径。
            value: 可 JSON 序列化的值。
        """
        self.write_bytes(path, json.dumps(value, indent=2, ensure_ascii=False).encode())

    def system_schema(
        self, source: PyIrBuilder, *, include_exprs: bool
    ) -> dict[str, object]:
        """返回剥离载荷、且内容键稳定的 SystemIR 字典。

        Args:
            source: 待序列化的 SystemIR 构建器。
            include_exprs: 是否保留表达式定义。

        Returns:
            去除会话级 `expr_id` 后的 schema 字典。

        Note:
            `expr_id` 是 Rust 分配的编写会话标识，同一个 Python 模型两次
            构造时可能从 `e1` 变成 `e2`，但它不改变表达式含义或拓扑。
            若把它留在规范键里，所有带表达式的模型都无法命中热缓存；递归
            规范化在 Rust 导出边界处理载荷摘要和这个显式非语义字段，算子、
            参数、元数据、路径与载荷校验和仍属于键的一部分。
        """
        return cast(
            dict[str, object],
            source._artifact_schema(include_exprs=include_exprs, canonical=True),
        )

    def publish(
        self,
        path: Path,
        *,
        kind: str,
        key: str,
        metadata: Mapping[str, object],
        dependencies: Mapping[str, Artifact],
        files: Mapping[ArtifactFile, Path],
    ) -> Artifact:
        """校验每个声明的文件都存在后发布 schema v5 artifact 清单。

        Args:
            path: 本次发布的 artifact 目录。
            kind: artifact 种类。
            key: artifact 内容键。
            metadata: 写入清单的元数据。
            dependencies: 依赖名到 artifact 的映射。
            files: 文件角色到路径的映射。

        Returns:
            刚发布的 artifact。

        Raises:
            FileNotFoundError: 声明的文件不存在。
            ValueError: 文件不在发布目录内。
        """
        path = path.resolve()
        path.mkdir(parents=True, exist_ok=True)
        file_entries: dict[str, dict[str, object]] = {}
        for role, file_path in files.items():
            resolved = file_path.resolve()
            if not resolved.is_file():
                raise FileNotFoundError(
                    f"Cannot publish missing artifact file {role.value!r}: {resolved}"
                )
            try:
                relative = resolved.relative_to(path)
            except ValueError as error:
                raise ValueError(
                    f"Artifact file {resolved} must be inside {path}"
                ) from error
            data = resolved.read_bytes()
            file_entries[role.value] = {
                "path": relative.as_posix(),
                "size": len(data),
                "checksum": hashlib.sha256(data).hexdigest(),
            }

        manifest = {
            "schema_version": SCHEMA_VERSION,
            "kind": kind,
            "key": key,
            "metadata": dict(metadata),
            "dependencies": {
                name: os.path.relpath(artifact.manifest_path, path)
                for name, artifact in dependencies.items()
            },
            "files": file_entries,
        }
        self.write_json(path / "manifest.json", manifest)
        return self.open(path, expected_kind=kind, cache_hit=False)

    def open(
        self,
        path: str | Path,
        *,
        expected_kind: str | None = None,
        cache_hit: bool = True,
    ) -> Artifact:
        """递归加载并校验完整的 schema v5 artifact 依赖图。

        Args:
            path: artifact 目录或清单路径。
            expected_kind: 期望的 artifact 种类，默认 None 表示不校验。
            cache_hit: 标记该 artifact 是否来自缓存命中，默认 True。

        Returns:
            校验通过的 artifact。

        Raises:
            ValueError: schema 不受支持、清单格式错误、出现依赖环、文件角色
                重复或校验和不匹配。
            FileNotFoundError: 清单文件不存在。
        """
        resolved = Path(path).resolve()
        manifest_path = (
            resolved if resolved.name == "manifest.json" else resolved / "manifest.json"
        )
        loaded: dict[Path, Artifact] = {}
        active: list[Path] = []

        def load_manifest(current: Path) -> Artifact:
            current = current.resolve()
            if current in loaded:
                return loaded[current]
            if current in active:
                cycle = " -> ".join(path.as_posix() for path in (*active, current))
                raise ValueError(f"Artifact dependency cycle detected: {cycle}")
            if not current.is_file():
                raise FileNotFoundError(
                    f"FlyRuler artifact manifest not found: {current}"
                )

            raw = json.loads(current.read_text(encoding="utf-8"))
            if not isinstance(raw, dict) or raw.get("schema_version") != SCHEMA_VERSION:
                raise ValueError(
                    "Unsupported FlyRuler artifact schema; "
                    f"recompile this model: {current}"
                )
            kind = raw.get("kind")
            key = raw.get("key")
            metadata = raw.get("metadata")
            dependency_entries = raw.get("dependencies")
            file_entries = raw.get("files")
            if (
                not isinstance(kind, str)
                or kind
                not in {"system", "plan", "program", "native", "project", "bundle"}
                or not isinstance(key, str)
                or not isinstance(metadata, dict)
                or not isinstance(dependency_entries, dict)
                or not isinstance(file_entries, dict)
            ):
                raise ValueError(f"Malformed FlyRuler artifact manifest: {current}")

            active.append(current)
            dependencies: dict[str, Artifact] = {}
            for name, relative in dependency_entries.items():
                if not isinstance(name, str) or not isinstance(relative, str):
                    raise ValueError(f"Invalid artifact dependency in {current}")
                dependencies[name] = load_manifest(
                    (current.parent / relative).resolve()
                )
            active.pop()

            # 依赖文件经由子 artifact 对外暴露。共享图节点可能由
            # 多条边到达；角色与路径都相同的重复项无害，而两个不同文件
            # 声明同一个带类型的角色会让公开查找产生歧义，
            # 因此被拒绝。
            files: dict[ArtifactFile, Path] = {}
            for dependency in dependencies.values():
                for role, dependency_file in dependency.files.items():
                    existing = files.get(role)
                    if existing is not None and existing != dependency_file:
                        raise ValueError(
                            f"Duplicate artifact file role {role.value!r}: "
                            f"{existing} and {dependency_file}"
                        )
                    files[role] = dependency_file

            for raw_role, raw_entry in file_entries.items():
                if not isinstance(raw_role, str) or not isinstance(raw_entry, dict):
                    raise ValueError(f"Invalid artifact file entry in {current}")
                try:
                    role = ArtifactFile(raw_role)
                except ValueError as error:
                    raise ValueError(
                        f"Unknown artifact file role {raw_role!r}: {current}"
                    ) from error
                relative = raw_entry.get("path")
                size = raw_entry.get("size")
                checksum = raw_entry.get("checksum")
                if (
                    not isinstance(relative, str)
                    or not isinstance(size, int)
                    or not isinstance(checksum, str)
                ):
                    raise ValueError(
                        f"Incomplete artifact file entry {raw_role!r}: {current}"
                    )
                target = (current.parent / relative).resolve()
                if not target.is_file():
                    raise ValueError(f"Artifact file is missing: {target}")
                data = target.read_bytes()
                if len(data) != size or hashlib.sha256(data).hexdigest() != checksum:
                    raise ValueError(f"Artifact checksum mismatch: {target}")
                existing = files.get(role)
                if existing is not None and existing != target:
                    raise ValueError(
                        f"Duplicate artifact file role {role.value!r}: "
                        f"{existing} and {target}"
                    )
                files[role] = target

            artifact = Artifact(
                kind=cast(ArtifactKind, kind),
                key=key,
                path=current.parent,
                cache_hit=cache_hit,
                files=files,
                dependencies=dependencies,
                metadata=cast(dict[str, object], metadata),
            )
            loaded[current] = artifact
            return artifact

        artifact = load_manifest(manifest_path)
        if expected_kind is not None and artifact.kind != expected_kind:
            raise ValueError(
                f"Expected FlyRuler {expected_kind} artifact, got "
                f"{artifact.kind}: {manifest_path}"
            )
        return artifact

    def locate_program(
        self, source: PyIrBuilder, spec: ProgramArtifactSpec
    ) -> ProgramArtifactLocation:
        """在不调用 Rust 编译器的前提下计算各阶段内容键。

        Args:
            source: SystemIR 构建器。
            spec: 后端 artifact 的内容键输入。

        Returns:
            各阶段目录与内容键。
        """
        canonical_ir = self.system_schema(source, include_exprs=True)
        system_key = self.content_key(
            {"schema": SCHEMA_VERSION, "system_ir": canonical_ir}
        )

        extension = Path(_core.__file__)
        compiler_digest = hashlib.sha256(extension.read_bytes())
        compiler_digest.update(f"plan-schema:{PLAN_SCHEMA_VERSION}".encode())
        compiler_fingerprint = compiler_digest.hexdigest()
        plan_key = self.content_key(
            {
                "schema": PLAN_SCHEMA_VERSION,
                "system": system_key,
                "compiler": compiler_fingerprint,
            }
        )

        codegen_dir = Path(__file__).resolve().parent.parent / "codegen"
        backend_paths = (
            tuple(sorted((codegen_dir / "python").rglob("*.py")))
            + tuple(sorted((codegen_dir / "python" / "templates").rglob("*.jinja2")))
            + (codegen_dir / "resources.py", codegen_dir / "sparse.py")
        )
        if spec.backend == "torch":
            backend_paths += (codegen_dir.parent / "runtime" / "torch.py",)
        if spec.backend == "jax":
            backend_paths += (codegen_dir / "jax" / "resources.py",)
        if spec.backend == "casadi":
            backend_paths += (
                codegen_dir / "casadi" / "functions.py",
                codegen_dir / "casadi" / "persistence.py",
                codegen_dir / "casadi" / "linalg.py",
                codegen_dir / "casadi" / "blocks.py",
                codegen_dir.parent / "casadi_options.py",
                codegen_dir / "casadi" / "resources.py",
            )
        distribution = {
            "numpy": "numpy",
            "casadi": "casadi",
            "jax": "jax",
            "torch": "torch",
        }.get(spec.backend)
        operator_identity = _fingerprint(source._operator_calls_json(), spec.backend)
        if operator_identity:
            backend_paths += (codegen_dir.parent / "ops.py",)
        program_key = self.content_key(
            {
                "schema": SCHEMA_VERSION,
                "plan": plan_key,
                "backend": spec.backend,
                **({"operators": operator_identity} if operator_identity else {}),
                "backend_options": spec.backend_options,
                **(
                    {"casadi_options": spec.casadi._metadata()}
                    if spec.backend == "casadi"
                    else {}
                ),
                "backend_library": (
                    importlib.metadata.version(distribution)
                    if distribution is not None
                    else "custom"
                ),
                "dt": spec.dt,
                "integrator": spec.integrator,
                "so3_integrator": spec.so3_integrator,
                "prune_unused": spec.prune_unused,
            },
            backend_paths,
        )
        model_name = re.sub(r"[^a-zA-Z0-9_.-]+", "_", source.name).strip("_") or "model"
        system_dir = self.root / model_name / system_key
        return ProgramArtifactLocation(
            root=self.root,
            system_key=system_key,
            plan_key=plan_key,
            program_key=program_key,
            system_dir=system_dir,
            plan_dir=system_dir / "plans" / plan_key,
            program_dir=system_dir / "programs" / spec.backend / program_key,
            system_ir=canonical_ir,
        )

    def load_plan(self, location: ProgramArtifactLocation) -> PyCompiledPlan | None:
        """加载缓存的编译计划。

        Args:
            location: 各阶段目录与内容键。

        Returns:
            缓存的编译计划；计划清单不存在时返回 None。

        Raises:
            ValueError: 计划 artifact 的 schema 版本不受支持。
        """
        manifest = location.plan_dir / "manifest.json"
        if not manifest.is_file():
            return None
        artifact = self.open(manifest, expected_kind="plan")
        if artifact.metadata.get("plan_schema_version") != PLAN_SCHEMA_VERSION:
            raise ValueError(f"Unsupported FlyRuler plan artifact: {manifest}")
        return PyCompiledPlan.from_artifact_bytes(
            artifact.file(ArtifactFile.COMPILED_PLAN).read_bytes()
        )

    def publish_program(
        self,
        *,
        source: PyIrBuilder,
        plan: PyCompiledPlan,
        plan_bytes: bytes,
        source_code: str,
        location: ProgramArtifactLocation,
        spec: ProgramArtifactSpec,
        extra_files: Mapping[ArtifactFile, Path] | None = None,
        operator_requirements: tuple[dict[str, object], ...] = (),
        casadi_block_plan: tuple[BlockDecision, ...] = (),
    ) -> Artifact:
        """按依赖顺序发布 system、plan 与 backend 三层 artifact。

        Args:
            source: SystemIR 构建器。
            plan: 已编译的计划。
            plan_bytes: 计划的序列化字节。
            module: 生成的后端模块。
            location: 各阶段目录与内容键。
            spec: 后端 artifact 的内容键输入。

        Returns:
            发布完成的后端 artifact。

        Raises:
            FileNotFoundError: 待发布的文件缺失。
            ValueError: 文件不在发布目录内，或清单内容非法。

        Note:
            只有系统清单不存在时才收集载荷，这是大模型热缓存的关键不变量：
            新的后端或积分设置会复用已经压缩好的系统资产。
        """
        system_path = location.system_dir / "system"
        system_manifest = system_path / "manifest.json"
        if system_manifest.is_file():
            system_artifact = self.open(system_manifest, expected_kind="system")
        else:
            system_ir = system_path / "system_ir.json"
            self.write_json(
                system_ir,
                self.system_schema(source, include_exprs=False),
            )
            arrays = PAYLOADS.collect(
                (
                    plan.param_defaults,
                    plan.state_defaults,
                    plan.discrete_state_defaults,
                    plan.resources,
                )
            )
            system_files = {ArtifactFile.SYSTEM_IR: system_ir}
            if arrays:
                assets = system_path / "assets.npz"
                staging = assets.with_name(f".{assets.name}.{os.getpid()}.tmp.npz")
                PAYLOADS.save(staging, arrays)
                staging.replace(assets)
                system_files[ArtifactFile.ASSETS] = assets
            system_artifact = self.publish(
                system_path,
                kind="system",
                key=location.system_key,
                metadata={"name": source.name},
                dependencies={},
                files=system_files,
            )

        plan_file = location.plan_dir / "compiled_plan.bin.zst"
        self.write_bytes(plan_file, plan_bytes)
        layout = plan.layout
        plan_summary = location.plan_dir / "plan_summary.json"
        self.write_json(
            plan_summary,
            {
                "schema_version": PLAN_SCHEMA_VERSION,
                "execution_order": plan.execution_order,
                "blocks": sorted(plan.block_programs),
                "resources": sorted(plan.resources),
                "parameter_defaults": sorted(plan.param_defaults),
                "state_defaults": sorted(plan.state_defaults),
                "discrete_state_defaults": sorted(plan.discrete_state_defaults),
                "dimensions": None
                if layout is None
                else {
                    "x": layout.dimensions.n_continuous_states,
                    "xd": layout.dimensions.n_discrete_states,
                    "u": layout.dimensions.n_inputs,
                    "p": layout.dimensions.n_parameters,
                    "y": layout.dimensions.n_outputs,
                    "e": plan.effect_plan.total_size,
                },
            },
        )
        plan_artifact = self.publish(
            location.plan_dir,
            kind="plan",
            key=location.plan_key,
            metadata={"plan_schema_version": PLAN_SCHEMA_VERSION},
            dependencies={"system": system_artifact},
            files={
                ArtifactFile.COMPILED_PLAN: plan_file,
                ArtifactFile.PLAN_SUMMARY: plan_summary,
            },
        )

        source_path = location.program_dir / f"generated_{spec.backend}_flyruler.py"
        self.write_bytes(source_path, source_code.encode())
        layout_path = location.program_dir / "layout.json"
        spaces = {
            "x": plan.x_plan,
            "xdot": plan.xdot_plan,
            "xd": plan.xd_plan,
            "u": plan.u_plan,
            "p": plan.p_plan,
            "y": plan.y_plan,
            "effects": plan.effect_plan,
        }
        self.write_json(
            layout_path,
            {
                key: {
                    "kind": space.kind,
                    "total_size": space.total_size,
                    "variables": [
                        {
                            "path": ref.path,
                            "name": ref.name,
                            "shape": ref.dim,
                            "start": ref.start,
                            "size": ref.size,
                            "unit": ref.unit,
                            "description": ref.description,
                            "has_default": ref.default_value is not None,
                            "manifold": ref.manifold,
                            "representation": ref.representation,
                        }
                        for ref in space.refs
                    ],
                }
                for key, space in spaces.items()
                if space is not None
            },
        )
        backend_files = {
            ArtifactFile.BACKEND_SOURCE: source_path,
            ArtifactFile.LAYOUT: layout_path,
        }
        if extra_files is not None:
            backend_files.update(extra_files)
        distribution = {
            "numpy": "numpy",
            "casadi": "casadi",
            "jax": "jax",
            "torch": "torch",
        }.get(spec.backend)
        return self.publish(
            location.program_dir,
            kind="program",
            key=location.program_key,
            metadata={
                **(
                    {"operators": list(operator_requirements)}
                    if operator_requirements
                    else {}
                ),
                "casadi_blocks": [decision.details() for decision in casadi_block_plan],
                "backend": spec.backend,
                "backend_options": spec.backend_options,
                **(
                    {"casadi_options": spec.casadi._metadata()}
                    if spec.backend == "casadi"
                    else {}
                ),
                "backend_library": (
                    importlib.metadata.version(distribution)
                    if distribution is not None
                    else "custom"
                ),
                "dt": spec.dt,
                "integrator": spec.integrator,
                "so3_integrator": spec.so3_integrator,
                "prune_unused": spec.prune_unused,
            },
            dependencies={"plan": plan_artifact},
            files=backend_files,
        )
