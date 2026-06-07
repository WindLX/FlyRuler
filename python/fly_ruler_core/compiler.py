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
- ``CompilerSpec`` — 编译规格 (integrator, dt, codegen_backend)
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
# CompilerSpec
# =========================================================


@dataclass
class CompilerSpec:
    """编译规格。

    Attributes
    ----------
    integrator:
        积分器方法名称: ``"rk4"`` / ``"euler"`` / ``"midpoint"`` / …
        或 ``None``（不绑定积分器）。CodeGen 不消费此字段——它仅供
        下游仿真循环使用。
    dt:
        仿真步长。
    codegen_backend:
        代码生成后端名称: ``"numpy"`` / ``"casadi"`` / ``"jax"``。
    output_dir:
        可选，生成代码的输出目录。若设置，编译后的 Python 源码将写入
        ``<output_dir>/<system_name>_<backend>_flyruler.py``，方便用户
        直接阅读和调试生成的代码。
    """

    integrator: str | None = None
    dt: float = 0.01
    codegen_backend: str = "numpy"
    output_dir: str | None = None


# =========================================================
# Compiler
# =========================================================


class Compiler(Generic[Symbol]):
    """将 ``PyIrBuilder`` 编译为 ``CompiledModel``。

    Usage::

        from fly_ruler_core.core.runtime import NumPyBackend
        spec = CompilerSpec(integrator="rk4", dt=0.01)
        compiler = Compiler(spec)
        model = compiler.compile(builder, NumPyBackend)
    """

    _CODEGEN_BACKENDS: dict[str, str] = {
        "numpy": "NumPyCodeGen",
        "casadi": "CasADiCodeGen",
        "jax": "JAXCodeGen",
    }

    def __init__(self, spec: CompilerSpec | None = None):
        self.spec = spec or CompilerSpec()

    # ------------------------------------------------------------------
    # Backend resolution
    # ------------------------------------------------------------------

    def _get_codegen_backend(self):  # type: ignore[no-untyped-def]
        """Resolve the CodeGen backend from ``CompilerSpec.codegen_backend``."""
        backend_name = self.spec.codegen_backend
        base_name = self._CODEGEN_BACKENDS.get(backend_name)
        if base_name is None:
            available = list(self._CODEGEN_BACKENDS.keys())
            raise ValueError(
                f"Unknown codegen backend '{backend_name}'. Available: {available}"
            )

        from fly_ruler_core.codegen import (
            CasADiCodeGen,
            JAXCodeGen,
            NumPyCodeGen,
        )

        _BACKENDS: dict[str, type[CodeGenBackend]] = {
            "numpy": NumPyCodeGen,
            "casadi": CasADiCodeGen,
            "jax": JAXCodeGen,
        }
        cls = _BACKENDS.get(backend_name)
        if cls is None:
            raise ValueError(f"Backend '{backend_name}' not available")
        return cls()

    # ------------------------------------------------------------------
    # Compilation entry point
    # ------------------------------------------------------------------

    def compile(
        self,
        source: PyIrBuilder,
        backend: type,
    ) -> CompiledModel[Symbol]:
        """Compile *source* into a ``CompiledModel``.

        Parameters
        ----------
        source:
            The ``PyIrBuilder`` produced by a ``@fr.system`` invocation.
        backend:
            Backend class for flat-vector pack/unpack (e.g. ``NumPyBackend``).
            The codegen backend is selected via ``CompilerSpec.codegen_backend``.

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

        codegen = self._get_codegen_backend()  # type: ignore[no-untyped-call]
        integrator = self.spec.integrator or "euler"
        module = codegen.generate(
            plan,
            resource_map=resource_map,
            dt=self.spec.dt,
            integrator=integrator,
            output_dir=self.spec.output_dir,
        )

        return CompiledModel(
            module=module,
            plan=plan,
            backend=backend,
            dt=self.spec.dt,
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
