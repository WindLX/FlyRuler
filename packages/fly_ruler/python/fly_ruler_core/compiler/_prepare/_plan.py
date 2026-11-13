"""接入 Rust 模型准备与错误诊断，不选择或生成目标。"""

from fly_ruler_core._core import PyCompiledPlan, PyCompiler
from fly_ruler_core.model.declaration import ModelDeclaration


def _compile_plan(definition: ModelDeclaration) -> PyCompiledPlan:
    """编译封口 Rust 声明，收集错误诊断并拒绝交付有结构错误的计划。"""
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
