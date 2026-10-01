"""`fly_ruler_core` 公开声明 API 的汇总导出。

集中导出 block/system 装饰器、声明函数以及 `fr.math`、`fr.resource`
两个命名空间，供 `import fly_ruler_core as fr` 使用。
"""

from .declarations import (
    connect,
    constrain,
    dstate,
    dynamics,
    effects,
    export,
    input,
    jacobian,
    next_step,
    output,
    param,
    state,
)
from .definitions import (
    BlockDefinition,
    SystemDefinition,
    block,
    system,
)
from .math_namespace import MathNamespace, math
from .resource_namespace import ResourceNamespace, resource

__all__ = [
    "BlockDefinition",
    "SystemDefinition",
    "block",
    "system",
    "input",
    "jacobian",
    "state",
    "dstate",
    "param",
    "output",
    "effects",
    "dynamics",
    "next_step",
    "constrain",
    "export",
    "connect",
    "MathNamespace",
    "math",
    "ResourceNamespace",
    "resource",
]
