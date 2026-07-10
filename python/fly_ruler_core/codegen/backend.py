"""CodeGen backend abstract base class.

Defines the interface that all code-generation backends must implement.

Concrete backends typically inherit from ``StructuralCodeGen`` which
provides the shared module structure (unpack/pack, block functions,
system-level orchestration).  See ``structural_codegen.py``.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from .._core import PyCompiledPlan, PyExprNode
from ..artifacts import GeneratedModule, ResourceMap
from ..basic import SO3Integrator


class CodeGenBackend(ABC):
    """Abstract base class for code-generation backends.

    Each concrete backend (NumPy, CasADi, JAX) implements ``generate()``
    and ``lower_expr()`` to produce backend-specific Python source code
    from a FlyRuler compilation plan.
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Backend name, e.g. ``"numpy"``, ``"casadi"``, ``"jax"``."""
        ...

    @abstractmethod
    def generate(
        self,
        plan: PyCompiledPlan,
        resource_map: ResourceMap | None = None,
        dt: float = 0.01,
        integrator: str = "euler",
        so3_integrator: SO3Integrator = "rkmk",
        output_dir: str | None = None,
    ) -> GeneratedModule[Any]:
        """Generate a complete Python module from a compilation plan.

        Parameters
        ----------
        plan : PyCompiledPlan
            Rust-compiled plan containing block programs, layouts, and metadata.
        resource_map : dict | None
            Optional mapping of resource path → raw resource data dict.
        dt : float
            Simulation timestep (default 0.01).
        integrator : str
            Integrator method name (e.g. ``"euler"``, ``"rk4"``, ``"midpoint"``).
            Codegens an inlined Butcher-tableau-based integrator.
        so3_integrator : str
            SO3 state integration strategy: ``"rkmk"`` for Lie-group RKMK,
            or ``"projected"`` for Euclidean quaternion integration followed
            by unit-norm projection.
        output_dir : str | None
            Optional output directory. When set, the generated Python source
            is written to ``<output_dir>/<plan_name>_<backend>_flyruler.py``
            for user inspection and debugging.

        Returns
        -------
        GeneratedModule
            Container with the generated source code and extracted callables.
        """
        ...

    @abstractmethod
    def generate_source(
        self,
        plan: PyCompiledPlan,
        resource_map: ResourceMap | None = None,
        dt: float = 0.01,
        integrator: str = "euler",
        so3_integrator: SO3Integrator = "rkmk",
        output_dir: str | None = None,
    ) -> str:
        """Generate source code only (no exec).

        Returns the complete Python source as a string.  Useful for
        testing and inspection when the target backend library is
        not installed.
        """
        ...

    @abstractmethod
    def lower_expr(
        self,
        node: PyExprNode,
        var_env: dict[str, str],
    ) -> str:
        """Lower a single ``PyExprNode`` to a Python source string.

        Parameters
        ----------
        node : PyExprNode
            The expression tree node to lower.
        var_env : dict[str, str]
            Mapping from signal path/name → Python variable name.

        Returns
        -------
        str
            A Python expression string that evaluates to the node's value.
        """
        ...
