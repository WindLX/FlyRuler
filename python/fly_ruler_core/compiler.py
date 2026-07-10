"""FlyRuler compiler entry point."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Generic, TypeVar, cast

from ._core import PyCompiledPlan, PyCompiler, PyIrBuilder
from .artifacts import GeneratedModule
from .backend_spec import Backend
from .basic import SO3Integrator
from .runtime import CompiledModel

ArrayT = TypeVar("ArrayT")


def _default_backend() -> Backend[Any]:
    from . import backends

    return backends.numpy


@dataclass
class CompilerSpec(Generic[ArrayT]):
    """Compilation settings.

    ``backend`` is a public backend object such as ``fr.backends.numpy``.
    Strings are intentionally not accepted.
    """

    backend: Backend[ArrayT] = field(default_factory=_default_backend)
    integrator: str | None = None
    so3_integrator: SO3Integrator = "rkmk"
    dt: float = 0.01
    output_dir: str | None = None


class Compiler(Generic[ArrayT]):
    """Compile a Rust-owned ``PyIrBuilder`` into a typed ``CompiledModel``."""

    def __init__(self, spec: CompilerSpec[ArrayT] | None = None):
        self.spec: CompilerSpec[ArrayT] = spec or CompilerSpec()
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

    def compile(self, source: PyIrBuilder) -> CompiledModel[ArrayT]:
        """Compile *source* into a ``CompiledModel``."""
        plan: PyCompiledPlan = PyCompiler.compile_from_builder(source)
        if plan.has_errors:
            raise ValueError(_format_compiler_diagnostics(plan))

        module = cast(
            GeneratedModule[ArrayT],
            self.spec.backend.create_codegen().generate(
                plan,
                dt=self.spec.dt,
                integrator=self.spec.integrator or "euler",
                so3_integrator=self.spec.so3_integrator,
                output_dir=self.spec.output_dir,
            ),
        )

        model = CompiledModel(
            module=module,
            plan=plan,
            backend=self.spec.backend,
            dt=self.spec.dt,
        )
        if self.spec.output_dir:
            output_dir = Path(self.spec.output_dir)
            plan_name = getattr(plan, "name", None) or "generated"
            model.source_path = str(
                output_dir / f"{plan_name}_{self.spec.backend.name}_flyruler.py"
            )
            model.export_layout_markdown(
                output_dir / f"{plan_name}_{self.spec.backend.name}_layout.md"
            )
        return model


def _format_compiler_diagnostics(plan: PyCompiledPlan) -> str:
    diagnostics = [
        diag for diag in plan.diagnostics_list if getattr(diag, "level", "") == "error"
    ]
    if not diagnostics:
        return "FlyRuler compilation failed with unknown diagnostics."

    lines = ["FlyRuler compilation failed:"]
    for index, diag in enumerate(diagnostics, start=1):
        lines.append("")
        lines.append(f"error[{index}]: {diag.message}")
        if diag.code:
            lines.append(f"  code: {diag.code}")
        if diag.location:
            lines.append(f"  location: {diag.location}")
        if diag.help:
            help_lines = str(diag.help).splitlines()
            if len(help_lines) == 1:
                lines.append(f"  help: {help_lines[0]}")
            else:
                lines.append("  help:")
                lines.extend(f"    {line}" for line in help_lines)
    return "\n".join(lines)
