"""Compiled model runtime wrapper."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Generic, TypeVar, cast

from .._core import PyCompiledPlan, PyVariableSpacePlan
from ..artifacts import ConstrainFn, DiscreteFn, GeneratedModule, StepFn
from ..backend_spec import Backend
from ..payloads import is_payload_ref, payload_ref_to_summary, resolve_payload_refs
from .variable import VariableView

ArrayT = TypeVar("ArrayT")


@dataclass
class CompiledModel(Generic[ArrayT]):
    """User-facing wrapper around a code-generated module."""

    module: GeneratedModule[ArrayT]
    plan: PyCompiledPlan
    backend: Backend[ArrayT]

    dt: float = 0.0
    source_path: str | None = None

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
            defaults=resolve_payload_refs(self.plan.param_defaults),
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
    def source_code(self) -> str:
        return self.module.source_code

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
    def source_path_str(self) -> str | None:
        return self.source_path

    @property
    def param_defaults(self) -> dict[str, object]:
        return cast(dict[str, object], resolve_payload_refs(self.plan.param_defaults))

    def _view(
        self,
        plan: PyVariableSpacePlan | None,
        *,
        defaults: dict[str, object] | None = None,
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
        snippet = (
            self.source_code[:500] + "..."
            if len(self.source_code) > 500
            else self.source_code
        )
        return {
            "backend": self.backend.name,
            "dt": self.dt,
            "source_code_snippet": snippet,
            "n_x": self.n_x,
            "n_u": self.n_u,
            "n_y": self.n_y,
            "execution_order": list(self.plan.execution_order),
        }

    def export_layout_markdown(
        self,
        path: str | Path | None = None,
        *,
        include_defaults: bool = False,
    ) -> str:
        """Export Markdown documentation for x/xdot/xd/u/p/y vector layouts."""
        sections = [
            ("x", self.x),
            ("xdot", self.xdot),
            ("xd", self.xd),
            ("u", self.u),
            ("p", self.p),
            ("y", self.y),
        ]
        lines = [
            "# FlyRuler Vector Layout",
            "",
            f"- backend: `{self.backend.name}`",
            f"- dt: `{self.dt}`",
            "",
        ]
        lines.extend(_generated_code_interface_markdown(self))
        for name, view in sections:
            lines.extend(_layout_section_markdown(name, view, include_defaults))
        text = "\n".join(lines).rstrip() + "\n"
        if path is not None:
            Path(path).write_text(text, encoding="utf-8")
        return text


def _generated_code_interface_markdown(model: CompiledModel[Any]) -> list[str]:
    source = model.source_path_str or "<generated module path>"
    return [
        "## Generated Code Interface",
        "",
        "The generated Python module is intentionally usable without importing "
        "`fly_ruler_core` at runtime. It exposes flat-vector functions and "
        "integer dimensions so users can integrate it into custom simulators.",
        "",
        "### Files",
        "",
        f"- source: `{source}`",
        "- assets: `<same basename>_assets.npz` when external payloads are used",
        "- layout: `<same basename>_layout.md` when generated via "
        "`CompilerSpec(output_dir=...)`",
        "",
        "Keep the `.npz` asset file in the same directory as the generated `.py` file.",
        "",
        "### Module constants",
        "",
        f"- `_N_X = {model.n_x}`",
        f"- `_N_XDOT = {model.n_xdot}`",
        f"- `_N_XD = {model.n_xd}`",
        f"- `_N_U = {model.n_u}`",
        f"- `_N_P = {model.n_p}`",
        f"- `_N_Y = {model.n_y}`",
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
    if is_payload_ref(value):
        summary = payload_ref_to_summary(cast(dict[str, object], value))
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
