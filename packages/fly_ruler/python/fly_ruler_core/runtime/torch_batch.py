"""由标量 PyTorch 模型构造定长可微批量视图。

`build_torch_batch_model` 用 `torch.func.vmap` 把标量生成函数提升为逐行批量
函数，不对样本做 Python 循环：连续、离散与约束函数把时间广播成逐行后映射整批；
可变时长流先收集非零时长行，只对活跃行做 vmap，再在 vmap 之外把结果散射回整批，
因此零时长行保持输入状态、不产生多余的动力学梯度，其余行仍保留自动微分依赖。
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, cast

from .batch import BatchModel
from .functions import (
    ConstrainFn,
    ContinuousResult,
    DiscreteFn,
    DiscreteResult,
    FlowFn,
    ObserveFn,
    RuntimeFunctions,
    StepFn,
)
from .model import TargetKind, TargetProvenance

if TYPE_CHECKING:
    from .backend import TorchArray
    from .model import TorchModel


def _require_torch() -> Any:
    """惰性导入 PyTorch，缺失时给出安装提示。

    Returns:
        已导入的 `torch` 模块。

    Raises:
        ImportError: 未安装 torch extra 时抛出。
    """
    try:
        import torch
    except ImportError as exc:
        raise ImportError(
            "Backend 'torch' is not available. "
            "Install it with 'pip install fly-ruler[torch]'."
        ) from exc
    return torch


def _expand_rows(
    torch: Any, value: TorchArray, rows: int, like: TorchArray
) -> TorchArray:
    """把共享标量或 `(rows, 1)` 值展平成 `(rows,)` 逐行向量。

    Args:
        torch: 已导入的 `torch` 模块。
        value: 共享标量、`(rows,)` 或 `(rows, 1)` 张量。
        rows: 目标行数。
        like: 提供 dtype 与 device 的参照张量。

    Returns:
        形状为 `(rows,)` 的张量。
    """
    if isinstance(value, torch.Tensor):
        if value.ndim == 0:
            return cast("TorchArray", value.expand(rows))
        return cast("TorchArray", value.reshape(rows))
    return cast(
        "TorchArray",
        torch.full((rows,), float(value), dtype=like.dtype, device=like.device),
    )


def build_torch_batch_model(
    model: TorchModel, batch_size: int
) -> BatchModel[TorchArray]:
    """把标量 Torch 模型提升为固定批大小的可微批量视图。

    Args:
        model: 使用 `TorchTarget` 编译的标量模型。
        batch_size: 每次调用的样本数，必须大于零。

    Returns:
        复用同一批编译函数、保留自动微分依赖的 `BatchModel`。

    Raises:
        ValueError: `batch_size` 小于 1 时抛出。
        ImportError: 未安装 torch extra 时抛出。
    """
    if batch_size < 1:
        raise ValueError("batch_size must be at least 1")
    torch = _require_torch()
    scalar = model.functions

    def continuous_step(
        t: TorchArray,
        x: TorchArray,
        xd: TorchArray,
        u: TorchArray,
        p: TorchArray,
    ) -> tuple[TorchArray, TorchArray, TorchArray, TorchArray]:
        result = scalar.continuous_fn(t, x, xd, u, p)
        return result.xdot, result.xd_next, result.y, result.effects

    batched_continuous = torch.func.vmap(continuous_step, in_dims=(0, 0, 0, 0, 0))

    def continuous_fn(
        t0: TorchArray,
        x0: TorchArray,
        xd0: TorchArray,
        u: TorchArray,
        p: TorchArray,
    ) -> ContinuousResult[TorchArray]:
        times = _expand_rows(torch, t0, int(x0.shape[0]), x0)
        values = cast(
            "tuple[TorchArray, TorchArray, TorchArray, TorchArray]",
            batched_continuous(times, x0, xd0, u, p),
        )
        return ContinuousResult(*values)

    discrete_scalar = scalar.discrete_fn
    batched_discrete_fn: DiscreteFn[TorchArray] | None = None
    if discrete_scalar is not None:

        def discrete_step(
            t: TorchArray,
            x: TorchArray,
            xd: TorchArray,
            u: TorchArray,
            p: TorchArray,
        ) -> tuple[TorchArray, TorchArray, TorchArray, TorchArray]:
            result = discrete_scalar(t, x, xd, u, p)
            return result.x_next, result.xd_next, result.y, result.effects

        batched_discrete = torch.func.vmap(discrete_step, in_dims=(0, 0, 0, 0, 0))

        def discrete_fn(
            t0: TorchArray,
            x0: TorchArray,
            xd0: TorchArray,
            u: TorchArray,
            p: TorchArray,
        ) -> DiscreteResult[TorchArray]:
            times = _expand_rows(torch, t0, int(x0.shape[0]), x0)
            values = cast(
                "tuple[TorchArray, TorchArray, TorchArray, TorchArray]",
                batched_discrete(times, x0, xd0, u, p),
            )
            return DiscreteResult(*values)

        batched_discrete_fn = cast("DiscreteFn[TorchArray]", discrete_fn)

    constrain_scalar = scalar.constrain_fn
    batched_constrain_fn: ConstrainFn[TorchArray] | None = None
    if constrain_scalar is not None:
        batched_constrain = torch.func.vmap(constrain_scalar, in_dims=(0, 0, 0, 0, 0))

        def constrain_fn(
            t0: TorchArray,
            x0: TorchArray,
            xd0: TorchArray,
            u: TorchArray,
            p: TorchArray,
        ) -> TorchArray:
            times = _expand_rows(torch, t0, int(x0.shape[0]), x0)
            return cast("TorchArray", batched_constrain(times, x0, xd0, u, p))

        batched_constrain_fn = cast("ConstrainFn[TorchArray]", constrain_fn)

    observe_scalar = scalar.observe_fn
    batched_observe_fn: ObserveFn[TorchArray] | None = None
    if observe_scalar is not None:
        batched_observe = torch.func.vmap(observe_scalar, in_dims=(0, 0, 0, 0, 0))

        def observe_fn(
            t0: TorchArray,
            x0: TorchArray,
            xd0: TorchArray,
            u: TorchArray,
            p: TorchArray,
        ) -> TorchArray:
            times = _expand_rows(torch, t0, int(x0.shape[0]), x0)
            return cast("TorchArray", batched_observe(times, x0, xd0, u, p))

        batched_observe_fn = cast("ObserveFn[TorchArray]", observe_fn)

    flow_nonzero = model._flow_nonzero_fn
    batched_flow_fn: FlowFn[TorchArray] | None = None
    if flow_nonzero is not None:
        batched_flow = torch.func.vmap(flow_nonzero, in_dims=(0, 0, 0, 0, 0, 0))

        def flow_fn(
            t0: TorchArray,
            x0: TorchArray,
            xd0: TorchArray,
            u: TorchArray,
            p: TorchArray,
            duration_s: TorchArray,
        ) -> TorchArray:
            rows = int(x0.shape[0])
            times = _expand_rows(torch, t0, rows, x0)
            durations = _expand_rows(torch, duration_s, rows, x0)
            active = durations != 0
            if bool(active.all()):
                return cast(
                    "TorchArray",
                    batched_flow(times, x0, xd0, u, p, durations),
                )
            index = active.nonzero(as_tuple=False).reshape(-1)
            if int(index.numel()) == 0:
                return x0.clone()
            picked = cast(
                "TorchArray",
                batched_flow(
                    times[index],
                    x0[index],
                    xd0[index],
                    u[index],
                    p[index],
                    durations[index],
                ),
            )
            # 散射发生在 vmap 之外：零时长行保持输入，且不携带动力学梯度。
            return x0.clone().index_copy(0, index, picked)

        batched_flow_fn = cast("FlowFn[TorchArray]", flow_fn)

    functions: RuntimeFunctions[TorchArray] = RuntimeFunctions(
        continuous_fn=cast("StepFn[TorchArray]", continuous_fn),
        discrete_fn=batched_discrete_fn,
        constrain_fn=batched_constrain_fn,
        observe_fn=batched_observe_fn,
        default_p_fn=scalar.default_p_fn,
        flow_fn=batched_flow_fn,
    )
    provenance = TargetProvenance(
        TargetKind.PYTHON_BATCH, "torch", model.provenance.key, batch_size
    )
    batch_model: BatchModel[TorchArray] = BatchModel(
        functions=functions,
        description=model.description,
        inspect=model.inspect,
        provenance=provenance,
        settings=model.settings,
        backend=model.backend,
        batch_size=batch_size,
        artifact=model.artifact,
        compilation_report=model.compilation_report,
    )
    return batch_model
