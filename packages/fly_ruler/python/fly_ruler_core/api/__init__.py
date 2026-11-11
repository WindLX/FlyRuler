"""`fly_ruler_core` 公开声明 API 的汇总导出。

集中导出 block/system 装饰器、声明函数以及 `fr.math`、`fr.resource`
两个命名空间，供 `from fly_ruler_core import api as fr` 使用。
"""

from fly_ruler_core.api.declarations import (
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
    time,
)
from fly_ruler_core.api.definitions import (
    BlockDefinition,
    ConfiguredBlockDefinition,
    ConfiguredSystemDefinition,
    SystemDefinition,
    block,
    system,
)
from fly_ruler_core.api.math_namespace import math
from fly_ruler_core.api.resource_namespace import resource

__all__ = [
    "BlockDefinition",
    "ConfiguredBlockDefinition",
    "ConfiguredSystemDefinition",
    "SystemDefinition",
    "block",
    "system",
    "time",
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
    "math",
    "resource",
]
