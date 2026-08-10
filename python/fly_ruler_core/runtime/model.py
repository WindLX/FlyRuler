"""Runtime ownership and public vector spaces for one compiled backend.

A :class:`CompiledModel` joins three immutable descriptions: the Rust plan
defines paths and slices, the generated module owns executable functions, and
the backend owns array construction.  A persistent :class:`Artifact` is only
provenance; execution remains valid without one when ``cache_policy='off'``.

Continuous SO3 states illustrate why the views are plan-driven.  ``x`` stores
four quaternion or nine matrix elements, while ``xdot`` stores the three
tangent coordinates declared by dynamics.  Consumers must never infer one
layout from the other by array length; ``VariableView`` exposes each compiled
space independently.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Generic, TypeVar, cast

from .._core import PyCompiledPlan, PyVariableSpacePlan
from ..artifacts import Artifact, ConstrainFn, DiscreteFn, GeneratedModule, StepFn
from ..backend_spec import Backend
from ..payloads import PAYLOADS
from ..progress import CompilationReport
from .backend import BuildValue, NumpyArray
from .variable import VariableView

ArrayT = TypeVar("ArrayT")


@dataclass
class CompiledModel(Generic[ArrayT]):
    """Executable functions plus path-keyed views over every flat ABI vector.

    During initialization, parameter payload refs are resolved once and then
    handed to ``p`` as defaults.  ``x/xd/u/p.build`` converts named values into
    backend-native flat vectors; ``x/xd/y/effects.read`` reverses that mapping.
    The generated numerical functions themselves accept only flat vectors.
    """

    module: GeneratedModule[ArrayT]
    plan: PyCompiledPlan
    backend: Backend[ArrayT]

    dt: float = 0.0
    artifact: Artifact | None = None
    compilation_report: CompilationReport | None = None

    x: VariableView[ArrayT] = field(init=False)
    xdot: VariableView[ArrayT] = field(init=False)
    xd: VariableView[ArrayT] = field(init=False)
    u: VariableView[ArrayT] = field(init=False)
    p: VariableView[ArrayT] = field(init=False)
    y: VariableView[ArrayT] = field(init=False)
    effects: VariableView[ArrayT] = field(init=False)

    def __post_init__(self) -> None:
        if not isinstance(self.backend, Backend):
            raise TypeError(
                "CompiledModel.backend must be a Backend instance "
                "such as fr.backends.numpy, fr.backends.casadi, or fr.backends.jax."
            )
        self.x = self._view(self.plan.x_plan)
        self.xdot = self._view(self.plan.xdot_plan)
        self.xd = self._view(self.plan.xd_plan)
        self.u = self._view(self.plan.u_plan)
        self.p = self._view(
            self.plan.p_plan,
            defaults=cast(
                dict[str, BuildValue[ArrayT]],
                PAYLOADS.resolve(self.plan.param_defaults),
            ),
        )
        self.y = self._view(self.plan.y_plan, buildable=False)
        self.effects = self._view(self.plan.effect_plan, buildable=False)

    @property
    def continuous_fn(self) -> StepFn[ArrayT]:
        return self.module.continuous_fn

    @property
    def discrete_fn(self) -> DiscreteFn[ArrayT]:
        if self.module.discrete_fn is None:
            raise RuntimeError("Generated module has no discrete_fn")
        return self.module.discrete_fn

    @property
    def constrain_fn(self) -> ConstrainFn[ArrayT]:
        if self.module.constrain_fn is None:
            raise RuntimeError("Generated module has no constrain_fn")
        return self.module.constrain_fn

    @property
    def n_x(self) -> int:
        return self.module.n_x

    @property
    def n_xdot(self) -> int:
        return self.module.n_xdot

    @property
    def n_xd(self) -> int:
        return self.module.n_xd

    @property
    def n_p(self) -> int:
        return self.module.n_p

    @property
    def n_u(self) -> int:
        return self.module.n_u

    @property
    def n_y(self) -> int:
        return self.module.n_y

    @property
    def n_e(self) -> int:
        """Number of scalar entries in the flat effects vector."""
        return self.module.n_e

    @property
    def param_defaults(self) -> dict[str, object]:
        return cast(dict[str, object], PAYLOADS.resolve(self.plan.param_defaults))

    def to_numpy(self, value: BuildValue[ArrayT], *, copy: bool = True) -> NumpyArray:
        """Transfer a backend value to a predictable host NumPy array.

        With the default ``copy=True`` the result is always ``float64``,
        C-contiguous, and writable. ``copy=False`` permits a read-only or
        backend-owned view and is intended only for immediate inspection.
        Symbolic CasADi values containing free variables must be evaluated
        before crossing this numerical host boundary.
        """
        return self.backend.to_numpy(value, copy=copy)

    def _view(
        self,
        plan: PyVariableSpacePlan | None,
        *,
        defaults: dict[str, BuildValue[ArrayT]] | None = None,
        buildable: bool = True,
    ) -> VariableView[ArrayT]:
        if plan is None:
            raise RuntimeError("Compiled plan missing variable-space plan")
        return VariableView(
            plan=plan,
            backend=self.backend,
            defaults=defaults,
            buildable=buildable,
            readable=True,
        )

    def dump(self) -> dict[str, object]:
        return {
            "backend": self.backend.name,
            "dt": self.dt,
            "n_x": self.n_x,
            "n_u": self.n_u,
            "n_y": self.n_y,
            "n_e": self.n_e,
            "execution_order": list(self.plan.execution_order),
            "artifact_key": self.artifact.key if self.artifact is not None else None,
        }


def render_layout_markdown(
    model: CompiledModel[Any], *, include_defaults: bool = False
) -> str:
    """Render the layout document stored with a backend artifact."""
    sections = [
        ("x", model.x),
        ("xdot", model.xdot),
        ("xd", model.xd),
        ("u", model.u),
        ("p", model.p),
        ("y", model.y),
        ("effects", model.effects),
    ]
    lines = [
        "# FlyRuler Vector Layout",
        "",
        f"- backend: `{model.backend.name}`",
        f"- dt: `{model.dt}`",
        "",
    ]
    lines.extend(_generated_code_interface_markdown(model))
    for name, view in sections:
        lines.extend(_layout_section_markdown(name, view, include_defaults))
    return "\n".join(lines).rstrip() + "\n"


def _generated_code_interface_markdown(model: CompiledModel[Any]) -> list[str]:
    return [
        "## Generated Code Interface",
        "",
        "The generated Python module is intentionally usable without importing "
        "`fly_ruler_core` at runtime. It exposes flat-vector functions and "
        "integer dimensions so users can integrate it into custom simulators.",
        "",
        "### Files",
        "",
        "- source: `Artifact.file(ArtifactFile.BACKEND_SOURCE)`",
        "- assets: referenced by the adjacent artifact `manifest.json` when "
        "external payloads are used",
        "- layout: `generated_<backend>_layout.md` in the same backend artifact",
        "",
        "When external payloads exist, preserve the backend manifest and its "
        "relative reference to the system-level `assets.npz` file.",
        "",
        "### Module constants",
        "",
        f"- `_N_X = {model.n_x}`",
        f"- `_N_XDOT = {model.n_xdot}`",
        f"- `_N_XD = {model.n_xd}`",
        f"- `_N_U = {model.n_u}`",
        f"- `_N_P = {model.n_p}`",
        f"- `_N_Y = {model.n_y}`",
        f"- `_N_E = {model.n_e}`",
        f"- `_DT = {model.dt!r}`",
        "",
        "### Functions",
        "",
        "- `default_p() -> p`: returns the default parameter vector with shape "
        "`(_N_P,)`.",
        "- `continuous_fn(t0, x0, xd0, u, p) -> (xdot, xd_next, y, effects)`: "
        "evaluates continuous dynamics and outputs.",
        "- `discrete_fn(t0, x0, xd0, u, p) -> "
        "(x_next, xd_next, y, effects)`: runs one inlined integrator step.",
        "- `constrain_fn(t0, x0, xd0, u, p) -> x_constrained`: applies declared "
        "state constraints when present.",
        "",
        "### Minimal manual usage",
        "",
        "```python",
        "import importlib.util",
        "import numpy as np",
        "",
        "spec = importlib.util.spec_from_file_location(",
        "    'generated_model', 'generated_numpy_flyruler.py'",
        ")",
        "mod = importlib.util.module_from_spec(spec)",
        "assert spec.loader is not None",
        "spec.loader.exec_module(mod)",
        "",
        "x = np.zeros(mod._N_X)",
        "xd = np.zeros(mod._N_XD)",
        "u = np.zeros(mod._N_U)",
        "p = mod.default_p()",
        "xdot, xd_next, y, effects = mod.continuous_fn(0.0, x, xd, u, p)",
        "x_next, xd_next, y, effects = mod.discrete_fn(0.0, x, xd, u, p)",
        "```",
        "",
        "Use the tables below to fill slices such as `x[start:stop]`, "
        "`u[start:stop]`, or `p[start:stop]` by complete path.",
        "",
        "SO3 `Quaternion` slices use scalar-first `[w, x, y, z]`; SO3 "
        "`RotationMatrix` slices use row-major 3x3 storage. Initialize them "
        "with `[1, 0, 0, 0]` or `np.eye(3).reshape(-1)`, not zeros.",
        "",
    ]


def _layout_section_markdown(
    name: str,
    view: VariableView[Any],
    include_defaults: bool,
) -> list[str]:
    lines = [
        f"## `{name}`",
        "",
        f"- total size: `{view.total_size}`",
        "",
        "| slice | path | name | dim | manifold | representation | "
        "unit | description | default |",
        "|---:|---|---|---|---|---|---|---|---|",
    ]
    rows = view.layout_rows()
    if not rows:
        lines.append("| - | - | - | - | - | - | - | - | - |")
        lines.append("")
        return lines
    for row in rows:
        default = _default_markdown(row["default_value"], include_defaults)
        lines.append(
            "| "
            f"`{row['start']}:{row['stop']}` | "
            f"`{row['path']}` | "
            f"`{row['name']}` | "
            f"`{_format_dim(row['dim'])}` | "
            f"{_escape_cell(row['manifold'] or '')} | "
            f"{_escape_cell(row['representation'] or '')} | "
            f"{_escape_cell(row['unit'])} | "
            f"{_escape_cell(row['description'])} | "
            f"{_escape_cell(default)} |"
        )
    lines.append("")
    return lines


def _default_markdown(value: object, include_defaults: bool) -> str:
    if value is None:
        return ""
    if PAYLOADS.is_ref(value):
        summary = cast(dict[str, object], PAYLOADS.for_json(value))
        return str(summary["summary"])
    if not include_defaults:
        return "inline default"
    return repr(value)


def _format_dim(dim: object) -> str:
    if isinstance(dim, tuple):
        return ",".join(str(item) for item in dim) if dim else "1"
    return str(dim)


def _escape_cell(value: object) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")
