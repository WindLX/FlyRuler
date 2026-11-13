"""绑定已有数值 Python 模块，不重新降低模型计划。"""

from __future__ import annotations

from collections.abc import Callable
from typing import cast

from fly_ruler_core.artifacts.target import TargetProgram
from fly_ruler_core.artifacts.types import ArtifactFile
from fly_ruler_core.operators._binding import _bind_calls
from fly_ruler_core.operators._requirements import _restore_requirements

from .bound import BoundProgram
from .functions import (
    ConstrainFn,
    ContinuousResult,
    DefaultPFn,
    DiscreteFn,
    DiscreteResult,
    FlowFn,
    ObserveFn,
    RuntimeFunctions,
    StepFn,
)


def _bind_source[ArrayT](target: TargetProgram[object]) -> BoundProgram[ArrayT]:
    """执行已有生成源码并为本次命名空间绑定算子函数；不调用 lowering 或发布流程。"""
    namespace: dict[str, object] = {"_EXTERNAL_PAYLOADS": dict(target.program.assets)}
    source = target.artifact.file(ArtifactFile.BACKEND_SOURCE).read_text(
        encoding="utf-8"
    )
    exec(
        compile(source, str(target.artifact.file(ArtifactFile.BACKEND_SOURCE)), "exec"),
        namespace,
    )
    namespace["_CALLS"] = _bind_calls(
        _restore_requirements(namespace.get("_OPERATOR_REQUIREMENTS", ()))
    )
    continuous = namespace.get("continuous_fn")
    if continuous is None:
        raise ValueError("Generated Python module has no continuous_fn")
    continuous_call = cast(
        Callable[..., tuple[ArrayT, ArrayT, ArrayT, ArrayT]], continuous
    )
    discrete_call = cast(
        Callable[..., tuple[ArrayT, ArrayT, ArrayT, ArrayT]], namespace["discrete_fn"]
    )

    def step(*args: object, **kwargs: object) -> ContinuousResult[ArrayT]:
        """把生成四元组投影为公开连续结果，不创建或复制数值数组。"""
        return ContinuousResult(*continuous_call(*args, **kwargs))

    def discrete(*args: object, **kwargs: object) -> DiscreteResult[ArrayT]:
        """把生成四元组投影为公开离散结果，保持字段顺序与数组身份。"""
        return DiscreteResult(*discrete_call(*args, **kwargs))

    return BoundProgram(
        RuntimeFunctions(
            continuous_fn=cast(StepFn[ArrayT], step),
            discrete_fn=cast(DiscreteFn[ArrayT], discrete),
            constrain_fn=cast(ConstrainFn[ArrayT], namespace["constrain_fn"]),
            default_p_fn=cast(DefaultPFn[ArrayT], namespace["default_p"]),
            flow_fn=cast(FlowFn[ArrayT] | None, namespace.get("flow_fn")),
            observe_fn=cast(
                ObserveFn[ArrayT] | None,
                namespace.get("observe_fn")
                if target.description.observe_available
                else None,
            ),
        )
    )
