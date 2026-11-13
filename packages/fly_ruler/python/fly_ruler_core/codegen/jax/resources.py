"""紧凑 cubic 的 JAX 构图与可继续求导的解析 JVP。

同一组归一化基函数产生值及偏导；以连续局部块读取和共享收缩减少
jacfwd 的中间张量。数学与边界依据见 core 后端开发文档。
"""

from collections.abc import Callable, Sequence
from typing import cast

import jax
import jax.numpy as jnp
from jax.typing import ArrayLike


def _build_cubic_interpolant(
    breaks: Sequence[ArrayLike],
    basis: Sequence[ArrayLike],
    coefficients: ArrayLike,
) -> Callable[[jax.Array], jax.Array]:
    """构造查询向量到多输出值的样条函数，保留可组合的坐标 AD。

    在 u=(q-left)/width 下，基函数导数为
    ((3*p3*u+2*p2)*u+p1)/width。JVP 复用末轴收缩前缀，
    以一轴导数权重形成对应偏导，再与查询方向相乘；不复制 D 份系数块。
    梯度本身的 JVP 复用各收缩前缀及其方向导数，直接得到 Hessian
    方向乘积；索引分段常量，多项式规则仍可继续求导，无阶数截断。

    Args:
        breaks: 每轴非退化 knot span 的边界。
        basis: 各轴归一化基函数的升幂系数，形状为 (span_count, 4, 4)。
        coefficients: 原轴顺序的紧凑系数张量，末轴为输出通道。

    Returns:
        输入形状 (D,)、输出形状 (M,) 的函数，支持 jit/vmap 与嵌套 JVP/VJP。
    """
    axis_breaks = tuple(jnp.asarray(a) for a in breaks)
    axis_basis = tuple(jnp.asarray(a) for a in basis)
    tensor = jnp.asarray(coefficients)
    dimensions = len(axis_breaks)
    # CPU 的方向前缀共享减少中间张量；GPU 上保留紧凑的一阶规则，
    # 避免显式二阶递推增加小 kernel 的分派。设备在固定表构图时确定。
    share_direction_prefix = all(
        device.platform == "cpu" for device in tensor.devices()
    )
    patch_shape = (4,) * dimensions + (tensor.shape[-1],)

    def local(
        q: jax.Array,
    ) -> tuple[jax.Array, list[jax.Array], list[jax.Array], list[jax.Array]]:
        """选择局部样条块并计算各轴权重及一、二阶导数，边界策略与准备结果一致。"""
        starts: list[jax.Array] = []
        weights: list[jax.Array] = []
        derivatives: list[jax.Array] = []
        second_derivatives: list[jax.Array] = []
        for axis in range(dimensions):
            nodes = axis_breaks[axis]
            index = (
                jnp.int32(0)
                if nodes.size == 2 and share_direction_prefix
                else jnp.clip(
                    jnp.searchsorted(nodes, q[axis], side="right") - 1,
                    0,
                    nodes.size - 2,
                )
            )
            width = nodes[index + 1] - nodes[index]
            u = (q[axis] - nodes[index]) / width
            p = axis_basis[axis][index]
            starts.append(index)
            weights.append(((p[:, 3] * u + p[:, 2]) * u + p[:, 1]) * u + p[:, 0])
            derivatives.append(((3 * p[:, 3] * u + 2 * p[:, 2]) * u + p[:, 1]) / width)
            second_derivatives.append((6 * p[:, 3] * u + 2 * p[:, 2]) / (width * width))
        # 四节点轴只有一个 span；其它轴的 start 也始终位于合法支撑范围。
        # 此处只选择胞，不裁切查询坐标，首末片延拓保持原样。
        patch = jax.lax.dynamic_slice(tensor, (*starts, jnp.int32(0)), patch_shape)
        return patch, weights, derivatives, second_derivatives

    def contract(patch: jax.Array, weight: jax.Array, axis: int) -> jax.Array:
        """沿指定网格轴收缩局部样条块，采用 JAX 最高乘加精度策略。"""
        return jnp.tensordot(
            patch, weight, axes=((axis,), (0,)), precision=jax.lax.Precision.HIGHEST
        )

    @jax.custom_jvp
    def jet(q: jax.Array) -> tuple[jax.Array, jax.Array]:
        """复用同一局部样条块返回值及完整一阶增益，供多方向线性化共享。"""
        patch, weights, derivatives, _ = local(q)
        columns: list[jax.Array] = []
        for axis in reversed(range(dimensions)):
            partial = contract(patch, derivatives[axis], axis)
            for remaining in reversed(range(axis)):
                partial = contract(partial, weights[remaining], remaining)
            columns.append(partial)
            patch = contract(patch, weights[axis], axis)
        return patch, jnp.stack(columns[::-1], axis=-1)

    @jet.defjvp
    def jet_jvp(
        primals: tuple[jax.Array], tangents: tuple[jax.Array]
    ) -> tuple[tuple[jax.Array, jax.Array], tuple[jax.Array, jax.Array]]:
        """使用一阶与二阶局部权重传播值和增益的切向量，不重复拟合样条。"""
        (q,), (q_dot,) = primals, tangents
        patch, weights, derivatives, second_derivatives = local(q)
        prefix_dot: jax.Array | None = None
        columns: list[jax.Array] = []
        column_dots: list[jax.Array] = []
        for axis in reversed(range(dimensions)):
            partial = contract(patch, derivatives[axis], axis)
            partial_dot = contract(patch, second_derivatives[axis] * q_dot[axis], axis)
            if prefix_dot is not None:
                partial_dot = partial_dot + contract(
                    prefix_dot, derivatives[axis], axis
                )
            for remaining in reversed(range(axis)):
                partial_dot = contract(
                    partial_dot, weights[remaining], remaining
                ) + contract(
                    partial, derivatives[remaining] * q_dot[remaining], remaining
                )
                partial = contract(partial, weights[remaining], remaining)
            columns.append(partial)
            column_dots.append(partial_dot)
            next_dot = contract(patch, derivatives[axis] * q_dot[axis], axis)
            if prefix_dot is not None:
                next_dot = next_dot + contract(prefix_dot, weights[axis], axis)
            prefix_dot = next_dot
            patch = contract(patch, weights[axis], axis)
        # 方向递推直接产生 H @ q_dot；不形成 M×D×D 的完整 Hessian。
        # 规则内仍是同一多项式的可微操作，更高阶混合 AD 可继续组合。
        return (
            (patch, jnp.stack(columns[::-1], axis=-1)),
            (cast(jax.Array, prefix_dot), jnp.stack(column_dots[::-1], axis=-1)),
        )

    @jax.custom_jvp
    def evaluate(q: jax.Array) -> jax.Array:
        """逐轴收缩局部样条权重并返回所有输出通道的值。"""
        patch, weights, _, _ = local(q)
        for axis in reversed(range(dimensions)):
            patch = contract(patch, weights[axis], axis)
        return patch

    @evaluate.defjvp
    def evaluate_jvp(
        primals: tuple[jax.Array], tangents: tuple[jax.Array]
    ) -> tuple[jax.Array, jax.Array]:
        """按已选共享策略取得值与增益或逐轴切向量，传播查询坐标的方向导数。"""
        (q,), (q_dot,) = primals, tangents
        if share_direction_prefix:
            value, gain = jet(q)
        else:
            value, weights, derivatives, _ = local(q)
            columns: list[jax.Array] = []
            for axis in reversed(range(dimensions)):
                partial = contract(value, derivatives[axis], axis)
                for remaining in reversed(range(axis)):
                    partial = contract(partial, weights[remaining], remaining)
                columns.append(partial)
                value = contract(value, weights[axis], axis)
            gain = jnp.stack(columns[::-1], axis=-1)
        tangent = jnp.matmul(gain, q_dot, precision=jax.lax.Precision.HIGHEST)
        return value, tangent

    return cast(Callable[[jax.Array], jax.Array], evaluate)
