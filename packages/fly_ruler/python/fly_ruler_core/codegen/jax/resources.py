"""紧凑 cubic 的 JAX 构图与可继续求导的解析 JVP。

同一组归一化基函数产生值及偏导；以连续局部块读取和共享收缩减少
jacfwd 的中间张量。数学与边界依据见 core 后端开发文档。
"""

from collections.abc import Callable, Sequence
from typing import cast

import jax
import jax.numpy as jnp
from jax.typing import ArrayLike


def build_cubic_interpolant(
    breaks: Sequence[ArrayLike],
    basis: Sequence[ArrayLike],
    coefficients: ArrayLike,
) -> Callable[[jax.Array], jax.Array]:
    """构造查询向量到多输出值的样条函数，保留可组合的坐标 AD。

    在 u=(q-left)/width 下，基函数导数为
    ((3*p3*u+2*p2)*u+p1)/width。JVP 复用末轴收缩前缀，
    以一轴导数权重形成对应偏导，再与查询方向相乘；不复制 D 份系数块。
    索引分段常量，JVP 中的多项式操作保持可微，无求导阶数截断。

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
    patch_shape = (4,) * dimensions + (tensor.shape[-1],)

    def local(q: jax.Array) -> tuple[jax.Array, list[jax.Array], list[jax.Array]]:
        starts: list[jax.Array] = []
        weights: list[jax.Array] = []
        derivatives: list[jax.Array] = []
        for axis in range(dimensions):
            nodes = axis_breaks[axis]
            index = jnp.clip(
                jnp.searchsorted(nodes, q[axis], side="right") - 1, 0, nodes.size - 2
            )
            width = nodes[index + 1] - nodes[index]
            u = (q[axis] - nodes[index]) / width
            p = axis_basis[axis][index]
            starts.append(index)
            weights.append(((p[:, 3] * u + p[:, 2]) * u + p[:, 1]) * u + p[:, 0])
            derivatives.append(((3 * p[:, 3] * u + 2 * p[:, 2]) * u + p[:, 1]) / width)
        # For not-a-knot splines, span_count = grid_size - 3, hence every
        # start is in [0, grid_size - 4]. No dynamic_slice boundary clamping
        # changes the selected patch. Full M output axis always starts at zero.
        patch = jax.lax.dynamic_slice(tensor, (*starts, jnp.int32(0)), patch_shape)
        return patch, weights, derivatives

    def contract(patch: jax.Array, weight: jax.Array, axis: int) -> jax.Array:
        return jnp.tensordot(
            patch, weight, axes=((axis,), (0,)), precision=jax.lax.Precision.HIGHEST
        )

    @jax.custom_jvp
    def evaluate(q: jax.Array) -> jax.Array:
        patch, weights, _ = local(q)
        for axis in reversed(range(dimensions)):
            patch = contract(patch, weights[axis], axis)
        return patch

    @evaluate.defjvp
    def evaluate_jvp(
        primals: tuple[jax.Array], tangents: tuple[jax.Array]
    ) -> tuple[jax.Array, jax.Array]:
        (q,), (q_dot,) = primals, tangents
        patch, weights, derivatives = local(q)
        reversed_columns: list[jax.Array] = []
        for axis in reversed(range(dimensions)):
            partial = contract(patch, derivatives[axis], axis)
            for remaining in reversed(range(axis)):
                partial = contract(partial, weights[remaining], remaining)
            reversed_columns.append(partial)
            patch = contract(patch, weights[axis], axis)
        gain = jnp.stack(reversed_columns[::-1], axis=-1)
        tangent = jnp.matmul(gain, q_dot, precision=jax.lax.Precision.HIGHEST)
        return patch, tangent

    return cast(Callable[[jax.Array], jax.Array], evaluate)


__all__: list[str] = []
