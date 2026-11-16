"""`fly_ruler_core` 公开声明 API 的汇总导出。

集中导出 block/system 装饰器、声明函数以及 `fr.math`、`fr.resource`
两个命名空间。用户代码统一使用 `import fly_ruler_core as fr`；本模块保留
声明职责的公开接口，包根直接引用同一对象。
"""

from fly_ruler_core._core import BuildBudgetError

from ._build import BuildOptions, build_options
from ._declarations import (
    connect,
    constrain,
    dstate,
    dynamics,
    effect,
    export,
    input,
    jacobian,
    next_step,
    output,
    param,
    state,
    time,
)
from ._definitions import (
    BlockDefinition,
    ConfiguredBlockDefinition,
    ConfiguredSystemDefinition,
    SystemDefinition,
    block,
    system,
)
from ._math import math
from ._resources import resource

__all__ = [
    "BuildOptions",
    "build_options",
    "BuildBudgetError",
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
    "effect",
    "dynamics",
    "next_step",
    "constrain",
    "export",
    "connect",
    "math",
    "resource",
]
