"""Rust preparation and user-facing diagnostics, independent of target generation."""

from fly_ruler_core._core import PyCompiledPlan, PyCompiler
from fly_ruler_core.model.declaration import ModelDeclaration


def compile_plan(definition: ModelDeclaration) -> PyCompiledPlan:
    plan = PyCompiler.compile_from_ir(definition.ir)
    if plan.has_errors:
        diagnostics = [item for item in plan.diagnostics_list if item.level == "error"]
        raise ValueError(
            "\n".join(
                [
                    "FlyRuler compilation failed:",
                    *(
                        f"error[{index}]: {item.message}"
                        for index, item in enumerate(diagnostics, 1)
                    ),
                ]
            )
        )
    return plan


__all__: list[str] = []
