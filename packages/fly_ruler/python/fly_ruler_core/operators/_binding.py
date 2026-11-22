"""生成构图或运行绑定时创建独立的算子函数快照和 Tensor 适配器。"""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

from fly_ruler_core.model.operators import OperatorDefinition, _call_key

from ._registry import BackendImplementation, OperatorBackend, OperatorFunction
from ._requirements import OperatorRequirement, _resolve_requirement

if TYPE_CHECKING:
    import casadi as ca
    import jax


def _bind_calls(
    requirements: tuple[OperatorRequirement, ...],
) -> dict[str, OperatorFunction[object]]:
    """绑定生成或运行所需函数；返回闭包不再查询注册表。

    Args:
        requirements: 已记录数学契约、能力与修订的目标调用要求。

    Returns:
        规范调用键到本次绑定独有的 Tensor 适配函数映射。
    """
    # Resolve all providers before invoking any factory; this binding owns the snapshot.
    implementations = tuple(_resolve_requirement(item) for item in requirements)
    result: dict[str, OperatorFunction[object]] = {}
    for item, implementation in zip(requirements, implementations, strict=True):
        key = _call_key(item.specification)
        if key in result:
            continue
        function = cast(BackendImplementation[object], implementation).factory(
            item.attributes
        )
        result[key] = _checked_function(function, item.definition, item.backend)
    return result


def _checked_function(
    function: OperatorFunction[object],
    definition: OperatorDefinition,
    backend: OperatorBackend,
) -> OperatorFunction[object]:
    """按声明 shape/dtype 恢复输入，并在后端原生值上验证输出。

    不把 JAX tracer 转为宿主数组，也不把 CasADi 符号当作数值求值。
    """
    # Each branch uses a typed backend boundary. Shape/dtype checks are static
    # under JAX transforms; no host conversion of traced arrays.
    if backend == "casadi":
        import casadi as ca

        def symbolic(*inputs: object) -> object:
            """按契约恢复 CasADi 输入形状并检查符号输出形状，不进行宿主数值求值。"""
            args = [
                ca.reshape(
                    cast("ca.SX | ca.MX | ca.DM", value),
                    *(
                        spec.shape
                        if len(spec.shape) == 2
                        else ((spec.shape[0], 1) if spec.shape else (1, 1))
                    ),
                )
                for value, spec in zip(inputs, definition.inputs, strict=True)
            ]
            output = cast("ca.SX | ca.MX | ca.DM", function(*args))
            shape = definition.output.shape
            expected = (
                shape if len(shape) == 2 else ((shape[0], 1) if shape else (1, 1))
            )
            if output.shape != expected:
                raise ValueError(
                    f"Operator {definition.id} returned {output.shape}, "
                    f"expected {expected}"
                )
            return output

        return symbolic
    if backend == "jax":
        import jax.numpy as jnp

        def jax_function(*inputs: object) -> object:
            """保留 JAX 追踪，恢复逻辑 dtype 与 shape，并在静态元数据上检查输出契约。"""
            args = []
            for value, spec in zip(inputs, definition.inputs, strict=True):
                array = jnp.asarray(cast("jax.Array", value))
                if spec.dtype == "Bool":
                    array = array.astype(jnp.bool_)
                elif not jnp.issubdtype(array.dtype, jnp.floating):
                    array = array.astype(jnp.asarray(0.0).dtype)
                args.append(array.reshape(spec.shape))
            output = jnp.asarray(cast("jax.Array", function(*args)))
            if output.shape != definition.output.shape or (
                not jnp.issubdtype(output.dtype, jnp.floating)
                if definition.output.dtype == "Float"
                else output.dtype != jnp.bool_
            ):
                raise ValueError(
                    f"Operator {definition.id} returned incorrect shape/dtype"
                )
            return output

        return jax_function
    import numpy as np

    def numpy_function(*inputs: object) -> object:
        """恢复 NumPy 输入的逻辑 dtype 与 shape，拒绝输出形状或类型违反契约。"""
        args = [
            np.asarray(
                value, dtype=np.bool_ if spec.dtype == "Bool" else float
            ).reshape(spec.shape)
            for value, spec in zip(inputs, definition.inputs, strict=True)
        ]
        output = np.asarray(function(*args))
        if output.shape != definition.output.shape or (
            not np.issubdtype(output.dtype, np.floating)
            if definition.output.dtype == "Float"
            else output.dtype != np.bool_
        ):
            raise ValueError(f"Operator {definition.id} returned incorrect shape/dtype")
        return output

    return numpy_function
