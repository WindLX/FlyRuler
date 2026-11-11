"""`fr.resource` 资源命名空间。

通过 `fr.resource` 声明外部资源。资源数据直接写入 Rust-owned SystemIR，
CodeGen 从编译后的 plan 读取资源 payload 并固化进生成模块。

支持 `interpolator(...)` 查找表与 `matrix_table(...)` 矩阵表。
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

from numpy.typing import ArrayLike

from fly_ruler_core._core import PyResource, _fr_resource, _get_current_builder
from fly_ruler_core.api.matrices import declare_matrix_table
from fly_ruler_core.codegen.resources import prepare_interpolator


class _ResourceNamespace:
    """资源声明命名空间，通过 `fr.resource` 访问。

    插值表与矩阵表使用同一 SystemIR 资源和 payload 生命周期。
    """

    def matrix_table(
        self,
        name: str,
        grid_points: Sequence[ArrayLike],
        values: ArrayLike,
        *,
        method: str = "linear",
        sparse: bool = False,
    ) -> PyResource:
        """声明返回二维矩阵的插值表，复用既有插值及导数规则。

        Args:
            name: 当前模型作用域内唯一的资源名。
            grid_points: 每轴有限、严格递增的一维节点；linear 至少两点，cubic 至少四点。
            values: 形状为 (*grid_shape, rows, columns) 的有限实数节点矩阵。
            method: linear 或 cubic，默认 linear。
            sparse: 仅删除所有节点均严格为零的位置，默认 False。

        Returns:
            查询结果逻辑形状为 (rows, columns) 的资源；不自动 squeeze。

        Note:
            sparse=True 时内部只插值可能非零的系数，@ 和转置保留紧凑结构。
            查询/状态导数保持；表数据固定，不根据运行参数默认值判零。
            CasADi 所需通道顺序在查询前准备，不改变矩阵逻辑行列或原始表数据。
            每个网格轴对应一个标量坐标；向量或矩阵坐标在声明时拒绝，
            不将其第一项当作整个坐标。批量求值使用后端批处理接口。

        Raises:
            ValueError: 矩阵、网格或坐标形状不符合声明契约。
        """
        return declare_matrix_table(
            name, grid_points, values, method=method, sparse=sparse
        )

    def interpolator(
        self,
        name: str,
        grid_points: Sequence[ArrayLike],
        values: ArrayLike,
        *,
        method: str = "linear",
        n_out: int | None = None,
        extrapolation: Literal["polynomial", "linear"] = "polynomial",
    ) -> PyResource:
        """声明一个查找表/插值器资源。

        Args:
            name: 资源名称，必须在当前 SystemIR 范围内唯一。
            grid_points: 每轴有限、严格递增的一维节点；linear 至少两点，cubic 至少四点。
            values: 网格点对应的输出值数组，前导维度须与网格长度一致。
            method: 插值方法，支持 `"linear"` 或 `"cubic"`，默认 `"linear"`。
            n_out: 输出维度；省略时从 `values` 推断，默认 `None`。
            extrapolation: polynomial延续端胞；linear选择cubic的边界切线延拓。

        Returns:
            PyResource: 表示已声明插值器资源的对象。

        Note:
            多维 ``linear`` 使用多线性插值。内部节点选择右侧胞，表外沿端胞
            外推。CasADi 与 JAX 保留胞内的混合导数；同一轴的二阶
            导数在胞内为零，跨轴混合导数可以非零。节点处的 AD 对应所选胞，
            不表示跨节点光滑。Native 生成代码沿用 CasADi 的表值与导数图，
            NumPy 只提供数值求值。

            每个网格轴传一个标量坐标，不把向量的第一项当作整个坐标。
            多轴查询写 table(q[0], q[1])；批量求值使用后端批处理接口。

            CasADi 一维 linear 直接求原节点多输出表；多维仍显式组合各轴权重。
            这些编译准备不增加用户选项，也不冻结非线性查询表达式的高阶导数。

            ``cubic`` 是固定表的多维张量积 not-a-knot 三次样条，域内 C²。
            声明时按轴准备紧凑系数，各后端对同一表达式求导；查询坐标不裁切，
            默认表外延续首末多项式片。extrapolation="linear"保留域内原样条，
            每个表外轴沿端点一阶切线延拓，多轴外推保留张量积混合项，跨边界C¹。
            三阶导数不保证跨 knot 连续。
            ``values.shape = (*grid_shape, *output_shape)``，尾部输出轴按原顺序
            展平为 ``n_out`` 个通道。求导对象仅为查询坐标。

        Raises:
            ValueError: 方法不受支持、网格或取值形状不合法时抛出。
        """
        builder = _get_current_builder()
        path = f"{builder.scope_path}::{name}"

        prepared = prepare_interpolator(
            path, grid_points, values, method, n_out, extrapolation=extrapolation
        )

        return _fr_resource(
            path,
            name,
            "interpolator",
            data=prepared.payload,
            input_dims=prepared.input_dims,
            output_dim=[prepared.n_out],
            value_shape=prepared.value_shape,
            grid_shape=prepared.grid_shape,
            method=prepared.method,
            n_out=prepared.n_out,
            output_shape=prepared.output_shape,
        )


# 单例实例，作为 `fr.resource` 被导出
resource = _ResourceNamespace()
"""`fr.resource` 暴露的资源声明命名空间单例。"""
