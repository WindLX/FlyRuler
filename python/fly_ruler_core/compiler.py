"""
FlyRuler 编译器模块
==================

将 ``SystemIR`` 编译为可执行的数学函数（纯 Python 代码生成）。

编译流程
--------
1. ``PyCompiler.compile_from_builder()`` 在 Rust 侧完成全部分析
2. Python 端通过 CodeGen backend 生成纯 Python 源码
3. 生成的源码通过 ``exec()`` 提取 callable，返回 ``CompiledModel``

核心类型
--------
- ``Compiler`` — 编译入口，只接受 ``PyIrBuilder``
- ``CompiledModel`` — 编译产物 (codegen/models.py),
  包含 continuous_fn, discrete_fn, constrain_fn 和变量空间
- ``CompilerSpec`` — 编译规格 (backend, integrator, dt)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Generic

from ._core import (
    PyCompiledPlan,
    PyCompiler,
    PyIrBuilder,
)
from .codegen.backend import CodeGenBackend
from .codegen.models import CompiledModel
from .core import Symbol

# =========================================================
# Backend mapping — single source of truth for codegen + runtime
# =========================================================

_CODEGEN_CLASSES: dict[str, type[CodeGenBackend]] = {}
_RUNTIME_CLASSES: dict[str, type] = {}


def _init_backend_maps() -> None:
    """Populate backend class maps lazily (avoids circular imports)."""
    if _CODEGEN_CLASSES:  # already initialized
        return
    from fly_ruler_core.codegen import (
        CasADiCodeGen,
        JAXCodeGen,
        NumPyCodeGen,
    )
    from fly_ruler_core.core.runtime import (
        CasADiBackend,
        JAXBackend,
        NumPyBackend,
    )

    _CODEGEN_CLASSES.update(
        {
            "numpy": NumPyCodeGen,
            "casadi": CasADiCodeGen,
            "jax": JAXCodeGen,
        }
    )
    _RUNTIME_CLASSES.update(
        {
            "numpy": NumPyBackend,
            "casadi": CasADiBackend,
            "jax": JAXBackend,
        }
    )


# =========================================================
# CompilerSpec
# =========================================================


@dataclass
class CompilerSpec:
    """编译规格。

    Attributes
    ----------
    backend:
        后端名称: ``"numpy"`` / ``"casadi"`` / ``"jax"``。
        同时决定 CodeGen 代码生成后端和运行时 flat-vector 后端。
    integrator:
        积分器方法名称: ``"rk4"`` / ``"euler"`` / ``"midpoint"`` / …
        或 ``None``（默认 ``"euler"``）。
    dt:
        仿真步长。
    output_dir:
        可选，生成代码的输出目录。若设置，编译后的 Python 源码将写入
        ``<output_dir>/<system_name>_<backend>_flyruler.py``，方便用户
        直接阅读和调试生成的代码。

    Usage::

        spec = CompilerSpec(backend="casadi", integrator="rk4", dt=0.01)
        compiler = Compiler(spec)
        model = compiler.compile(my_system())
    """

    backend: str = "numpy"
    integrator: str | None = None
    dt: float = 0.01
    output_dir: str | None = None

    # ------------------------------------------------------------------
    # Backwards-compat: codegen_backend aliases to backend
    # ------------------------------------------------------------------

    @property
    def codegen_backend(self) -> str:
        """Deprecated alias for ``backend``."""
        return self.backend

    @codegen_backend.setter
    def codegen_backend(self, value: str) -> None:
        self.backend = value


# =========================================================
# Compiler
# =========================================================


class Compiler(Generic[Symbol]):
    """将 ``PyIrBuilder`` 编译为 ``CompiledModel``。

    Usage::

        spec = CompilerSpec(backend="numpy", integrator="rk4", dt=0.01)
        compiler = Compiler(spec)
        model = compiler.compile(my_system())
    """

    def __init__(self, spec: CompilerSpec | None = None):
        self.spec = spec or CompilerSpec()

    # ------------------------------------------------------------------
    # Backend resolution
    # ------------------------------------------------------------------

    def _get_codegen_backend(self) -> CodeGenBackend:
        """Resolve the CodeGen backend from ``CompilerSpec.backend``."""
        _init_backend_maps()
        backend_name = self.spec.backend
        cls = _CODEGEN_CLASSES.get(backend_name)
        if cls is None:
            available = list(_CODEGEN_CLASSES.keys())
            raise ValueError(
                f"Unknown backend '{backend_name}'. Available: {available}"
            )
        return cls()

    def _get_runtime_backend(self) -> type:
        """Resolve the runtime (flat-vector) backend from ``CompilerSpec.backend``."""
        _init_backend_maps()
        backend_name = self.spec.backend
        cls = _RUNTIME_CLASSES.get(backend_name)
        if cls is None:
            available = list(_RUNTIME_CLASSES.keys())
            raise ValueError(
                f"Unknown backend '{backend_name}'. Available: {available}"
            )
        return cls

    # ------------------------------------------------------------------
    # Compilation entry point
    # ------------------------------------------------------------------

    def compile(
        self,
        source: PyIrBuilder,
        backend: type | None = None,
    ) -> CompiledModel[Symbol]:
        """Compile *source* into a ``CompiledModel``.

        Parameters
        ----------
        source:
            The ``PyIrBuilder`` produced by a ``@fr.system`` invocation.
        backend:
            Optional override for the flat-vector pack/unpack backend.
            If ``None`` (recommended), the backend is auto-resolved from
            ``CompilerSpec.backend``.  Pass a backend class only if you
            need a different pack/unpack backend than the codegen backend.

        Returns
        -------
        CompiledModel
            Compiled model with ``continuous_fn``, ``discrete_fn``,
            ``constrain_fn``, and variable-space accessors.
        """
        plan: PyCompiledPlan = PyCompiler.compile_from_builder(source)

        # Collect resource data from registry
        resource_map: dict[str, Any] = {}
        for path in source.resource_paths:
            data = self._get_resource_data(path)
            if data is not None:
                resource_map[path] = data

        codegen = self._get_codegen_backend()
        integrator = self.spec.integrator or "euler"
        module = codegen.generate(
            plan,
            resource_map=resource_map,
            dt=self.spec.dt,
            integrator=integrator,
            output_dir=self.spec.output_dir,
        )

        runtime_backend: type = (
            backend if backend is not None else self._get_runtime_backend()
        )

        return CompiledModel(
            module=module,
            plan=plan,
            backend=runtime_backend,
            dt=self.spec.dt,
            resource_data=resource_map if resource_map else None,
        )

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _get_resource_data(path: str) -> dict[str, Any] | None:
        """Read resource data from the Python-side registry.

        Returns None if the path is not found (no resource declared).
        """
        try:
            from .core.api.resource_namespace import (
                _RESOURCE_REGISTRY as _reg,
            )

            return _reg[path]
        except (KeyError, ImportError):
            return None
