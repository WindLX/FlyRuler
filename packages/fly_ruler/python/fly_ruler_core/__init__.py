"""FlyRuler 模型准备、目标生成、产物读取与工程导出入口。

模型声明从 `fly_ruler_core.api` 导入，执行实例由 `runtime.bind` 创建。
纯读产物可独立于数值执行层使用。
"""

from fly_ruler_core.codegen.options import CompileOptions
from fly_ruler_core.model.settings import ModelSettings

from . import artifacts, compiler, projects
from .operation import OperationContext

__all__ = [
    "compiler",
    "artifacts",
    "projects",
    "ModelSettings",
    "CompileOptions",
    "OperationContext",
]
