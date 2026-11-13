"""由同一资源目录构造 native 专用的显式只读输入图。"""

from __future__ import annotations

import ast
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from functools import partial
from itertools import product
from math import prod
from typing import TYPE_CHECKING, cast

import casadi as ca
import numpy as np
from numpy.typing import NDArray

from fly_ruler_core._core import PyExprNode
from fly_ruler_core._numeric.casadi import _build_shared_cubic_axis
from fly_ruler_core.codegen.assets import _AssetManifest
from fly_ruler_core.codegen.matrices import (
    _matrix_view,
    _MatrixAnalysis,
    _MatrixProduct,
)
from fly_ruler_core.codegen.options import CompileOptions
from fly_ruler_core.codegen.python.casadi_lowering import _CasADiExpressionLowerer
from fly_ruler_core.codegen.python.expression_program import (
    _build_expression_program,
    _ExpressionProgram,
    _LoweredExpressionProgram,
    _LoweredResult,
)
from fly_ruler_core.codegen.resources import (
    _CubicResource,
    _MatrixResource,
    _ResourceCatalog,
)
from fly_ruler_core.model.assets import _PAYLOADS, _PayloadRef

from .native_resources import (
    _add_interpolation,
    _build_interpolation,
    _build_linear_matrix_product,
    _NativeInterpolationLayout,
    _NativeResourceEntry,
    _NativeResourcePlan,
)

if TYPE_CHECKING:
    from fly_ruler_core._core import PyCompiledPlan
    from fly_ruler_core.artifacts.casadi import CasadiGraph
    from fly_ruler_core.codegen.python.analysis import _PythonPlanAnalysis
    from fly_ruler_core.model.description import ModelDescription
    from fly_ruler_core.model.settings import ModelSettings


@dataclass(frozen=True)
class _Matrix:
    """原生稀疏矩阵的逻辑形状、静态行指针和资源列索引登记。"""

    shape: tuple[int, int]
    pointers: NDArray[np.int64]
    columns: _NativeResourceEntry


class _NativeBindings:
    """构图闭包共用一个资源符号，运行时由 wrapper 提供真实地址。"""

    def __init__(
        self,
        catalog: _ResourceCatalog,
        assets: _AssetManifest,
        matrices: _MatrixAnalysis,
    ) -> None:
        """从活资源、资产和矩阵分析建立本次原生布局及符号访问，数学准备结果保持不变。"""
        self.plan = _NativeResourcePlan()
        self.literal_entries: dict[str, _NativeResourceEntry] = {}
        self.tables: dict[str, ca.Function] = {}
        self.products: dict[str, ca.Function] = {}
        self.product_views = matrices.products
        row_offsets: dict[str, _NativeResourceEntry] = {}
        self.constants: dict[str, _NativeResourceEntry] = {}
        self.matrices: dict[str, _Matrix] = {}
        self.matrix_shapes: dict[str, tuple[int, int]] = {}
        layouts: dict[str, _NativeInterpolationLayout] = {}
        shared: dict[str, tuple[_CubicResource, _NativeResourceEntry]] = {}
        for resource in catalog.specs:
            path = resource.path
            if isinstance(resource, _MatrixResource):
                self.matrix_shapes[path] = resource.shape
                if resource.sparsity is not None:
                    pointers = np.asarray(
                        _PAYLOADS.resolve(
                            resource.sparsity.row_ptr, assets=assets.source_arrays
                        ),
                        dtype=np.int64,
                    )
                    columns = np.asarray(
                        _PAYLOADS.resolve(
                            resource.sparsity.columns, assets=assets.source_arrays
                        ),
                        dtype=np.int64,
                    )
                    if np.any(columns < 0) or np.any(columns >= 2**53):
                        raise ValueError(
                            f"Native indices require exact binary64 integers: {path}"
                        )
                    row_offsets[path] = self.plan.add(
                        path, "row_ptr", pointers, source=resource.sparsity.row_ptr
                    )
                    entry = self.plan.add(
                        path, "columns", columns, source=resource.sparsity.columns
                    )
                    self.matrices[path] = _Matrix(resource.shape, pointers, entry)
                if resource.table is None:
                    self.constants[path] = self.plan.add(
                        path,
                        "values",
                        np.asarray(
                            _PAYLOADS.resolve(
                                resource.values, assets=assets.source_arrays
                            ),
                            dtype=np.float64,
                        ),
                        source=resource.values,
                    )
                    continue
                resource = resource.table
            if resource.n_out == 0:
                self.constants[path] = self.plan.add(path, "values", np.empty(0))
            elif isinstance(resource, _CubicResource):
                shared[path] = (
                    resource,
                    self.plan.add(
                        path,
                        "shared_coefficients",
                        resource.shared_coefficient_grid,
                        source=resource.shared_coefficients,
                    ),
                )
            else:
                layouts[path] = _add_interpolation(
                    self.plan,
                    path,
                    [
                        np.asarray(
                            _PAYLOADS.resolve(v, assets=assets.source_arrays),
                            dtype=np.float64,
                        )
                        for v in resource.grids
                    ],
                    resource.values_grid,
                    grid_sources=resource.grids,
                    value_source=resource.values,
                )
        candidates = {product.view.path for product in matrices.products.values()}
        for path in sorted(candidates):
            if (
                path in layouts
                and len(layouts[path].grids) == 1
                and not layouts[path].basis
                and path not in row_offsets
            ):
                row_offsets[path] = self.plan.add(
                    path,
                    "row_offsets",
                    np.arange(self.matrix_shapes[path][0], dtype=np.int64)
                    * self.matrix_shapes[path][1],
                )
        for key, ref in assets.literals.items():
            self.literal_entries[key] = self.plan.add(
                f"literal::{key}",
                "values",
                np.asarray(_PAYLOADS.resolve(ref, assets=assets.source_arrays)),
                source=ref,
            )
        self.plan.seal()
        for index, (path, (resource, entry)) in enumerate(shared.items()):
            q = ca.MX.sym(f"shared_cubic_{index}_point", len(resource.knots))
            prepared = [
                _build_shared_cubic_axis(
                    f"native_shared_{index}_axis_{axis}",
                    np.concatenate(
                        (
                            [float(resource.extrapolation == "linear")],
                            np.asarray(
                                _PAYLOADS.resolve(
                                    geometry, assets=assets.source_arrays
                                ),
                                dtype=np.float64,
                            ),
                        )
                    ),
                )(q[axis])
                for axis, geometry in enumerate(resource.knots)
            ]
            starts = [axis[0] for axis in prepared]
            shape = resource.grid_shape
            coefficients = self.plan.view(entry)
            value = ca.MX.zeros(resource.n_out, 1)
            # C 顺序使末网格轴的四个控制点连续；不展开整张 N-D 胞表。
            for corner in product(range(4), repeat=len(shape) - 1):
                offset = starts[-1] + sum(
                    (starts[i] + corner[i]) * prod(shape[i + 1 :])
                    for i in range(len(shape) - 1)
                )
                block = coefficients.get_nz(
                    False, ca.Slice(0, 4 * resource.n_out), offset * resource.n_out
                )
                local = ca.mtimes(
                    ca.reshape(block, resource.n_out, 4), prepared[-1][1:]
                )
                value += local * prod(
                    prepared[i][corner[i] + 1] for i in range(len(shape) - 1)
                )
            self.tables[path] = ca.Function(
                f"native_shared_cubic_{index}",
                [q, self.plan.symbol],
                [value],
                {"never_inline": True, "ad_weight": 0},
            )
        for index, (path, layout) in enumerate(layouts.items()):
            self.tables[path] = _build_interpolation(
                f"native_resource_{index}", self.plan, layout
            )
        for index, path in enumerate(sorted(candidates)):
            if (
                path not in layouts
                or len(layouts[path].grids) != 1
                or layouts[path].basis
            ):
                continue
            sparse = self.matrices.get(path)
            self.products[path] = _build_linear_matrix_product(
                f"native_product_{index}",
                self.plan,
                layouts[path],
                self.matrix_shapes[path],
                row_offsets[path],
                pointers=sparse.pointers if sparse is not None else None,
                columns=sparse.columns if sparse is not None else None,
            )
        self.resources: dict[str, Callable[[Sequence[ca.MX]], ca.MX]] = {
            spec.path: partial(self.evaluate, spec.path) for spec in catalog.specs
        }

    def literal(self, key: str) -> ca.MX:
        """固定字面量保留逻辑行列顺序，资源输入不作为用户可微变量。"""
        entry = self.literal_entries[key]
        value = self.plan.view(entry)
        if len(entry.shape) == 2:
            return ca.reshape(value, entry.shape[1], entry.shape[0]).T
        return value

    def evaluate(self, path: str, coordinates: Sequence[ca.MX]) -> ca.MX:
        """按路径求固定矩阵或插值资源，固定资源从统一只读输入取值。"""
        if path in self.constants:
            return self.plan.view(self.constants[path])
        return self.tables[path](ca.vertcat(*coordinates), self.plan.symbol)

    def product(self, path: str, q: ca.MX, right: ca.MX) -> ca.MX:
        """调用已建立的线性矩阵表乘积内核，右端按 CasADi 向量 ABI 打包。"""
        return self.products[path](q, ca.vec(right), self.plan.symbol)

    def multiply(
        self, path: str, values: ca.MX, right: ca.MX | ca.DM, transposed: bool
    ) -> ca.MX:
        """以静态稀疏结构及动态系数计算矩阵乘积，按 transposed 选择逻辑方向。"""
        matrix = self.matrices[path]
        right = ca.densify(ca.MX(right))
        m, n = matrix.shape
        columns = self.plan.view(matrix.columns)
        result = ca.MX.zeros(n if transposed else m, right.size2())
        for row in range(m):
            start, end = int(matrix.pointers[row]), int(matrix.pointers[row + 1])
            if start == end:
                continue
            indices = columns[start:end]
            for rhs in range(right.size2()):
                if transposed:
                    destination = indices + rhs * n
                    result.nz[destination] = (
                        result.nz[destination] + values[start:end] * right[row, rhs]
                    )
                else:
                    result[row, rhs] = ca.dot(
                        values[start:end], right.nz[indices + rhs * n]
                    )
        return result

    def dense(self, path: str, values: ca.MX, transposed: bool) -> ca.MX:
        """把紧凑系数恢复为逻辑完整矩阵；静态结构不随动态系数取值变化。"""
        matrix = self.matrices[path]
        result = ca.MX.zeros(*matrix.shape)
        columns = self.plan.view(matrix.columns)
        for row in range(matrix.shape[0]):
            start, end = int(matrix.pointers[row]), int(matrix.pointers[row + 1])
            if start != end:
                result.nz[row + columns[start:end] * matrix.shape[0]] = values[
                    start:end
                ]
        return result.T if transposed else result


class _NativeExpressionLowerer(_CasADiExpressionLowerer):
    """矩阵消费用数值索引输入，避免生成 CasADi 大型稀疏结构常量。"""

    def configure(self, bindings: _NativeBindings) -> None:
        """固定本次原生布局的字面量、融合乘积和稀疏视图，不改变原模型资源。"""
        self.literal_entries = bindings.literal_entries
        self.product_views = bindings.product_views
        self.product_paths = frozenset(bindings.products)
        self.active_products: dict[str, _MatrixProduct] = {}
        self.matrix_shapes = dict(bindings.matrix_shapes)
        self.sparse_shapes = {p: m.shape for p, m in bindings.matrices.items()}

    def literal(self, value: object) -> str:
        """把已登记字面量改为原生资源访问，其余字面量沿用 CasADi lowering。"""
        if _PAYLOADS.is_ref(value):
            key = cast(_PayloadRef, value)["asset_key"]
            if key in self.literal_entries:
                return f"_NATIVE_BINDINGS.literal({key!r})"
        return super().literal(value)

    def matrix_result(self, path: str, code: str) -> str:
        """紧凑稀疏结果保持系数表示，其余结果沿用普通矩阵恢复规则。"""
        return code if path in self.sparse_shapes else super().matrix_result(path, code)

    def lower_expr(
        self,
        node: PyExprNode,
        var_env: dict[str, str],
        references: Mapping[str, str] | None = None,
        *,
        expand_expr_id: str | None = None,
    ) -> str:
        """优先使用已有 SSA 引用和原生资源特化，其余表达式交给通用 CasADi lowering。"""
        if (
            references is not None
            and node.expr_id is not None
            and node.expr_id != expand_expr_id
            and node.expr_id in references
        ):
            return references[node.expr_id]
        args = node.args or []
        if node.expr_id in self.active_products:
            product = self.active_products[node.expr_id]
            coordinate = self.lower_expr(
                (product.call.args or [])[0], var_env, references
            )
            right = self.lower_expr(product.right, var_env, references)
            return (
                f"_NATIVE_BINDINGS.product({product.view.path!r}, "
                f"{coordinate}, {right})"
            )
        if node.op == "matmul":
            view = _matrix_view(args[0], self.sparse_shapes)
            if view is not None:
                values = self.lower_expr(args[0], var_env, references)
                right = self.lower_expr(args[1], var_env, references)
                return (
                    f"_NATIVE_BINDINGS.multiply({view.path!r}, {values}, "
                    f"{right}, {view.transposed!r})"
                )
        if (
            node.op == "transpose"
            and _matrix_view(node, self.sparse_shapes) is not None
        ):
            return self.lower_expr(args[0], var_env, references)
        return super().lower_expr(
            node, var_env, references, expand_expr_id=expand_expr_id
        )

    def lower_program(
        self,
        roots: Sequence[tuple[str, PyExprNode]],
        var_env: dict[str, str],
        *,
        program: _ExpressionProgram | None = None,
    ) -> _LoweredExpressionProgram:
        """按已分析的语义 SSA 发射原生表达式程序，保留实际结果与临时量顺序。"""
        if program is None:
            program = _build_expression_program(roots)
        products = {
            binding.node.expr_id: self.product_views[binding.node.expr_id]
            for binding in program.bindings
            if binding.node.expr_id in self.product_views
            and self.product_views[binding.node.expr_id].view.path in self.product_paths
        }
        self.active_products = {}
        materialized = super().lower_program(roots, var_env, program=program)
        uses = Counter(
            node.id
            for code in [
                *(a.code for a in materialized.assignments),
                *(r.code for r in materialized.results),
            ]
            for node in ast.walk(ast.parse(code, mode="eval"))
            if isinstance(node, ast.Name)
        )
        self.active_products = {
            key: product
            for key, product in products.items()
            if product.call.expr_id is not None
            and uses[program.references.get(product.call.expr_id, "")] == 1
        }
        lowered = (
            super().lower_program(roots, var_env, program=program)
            if self.active_products
            else materialized
        )
        if self.active_products:
            # Consumer substitution removes reads of the materialized matrix.
            # Python expression names retain semantic SSA aliases and CSE identity.
            needed = {
                node.id
                for result in lowered.results
                for node in ast.walk(ast.parse(result.code, mode="eval"))
                if isinstance(node, ast.Name)
            }
            kept = []
            for assignment in reversed(lowered.assignments):
                if assignment.name in needed:
                    kept.append(assignment)
                    needed.update(
                        node.id
                        for node in ast.walk(ast.parse(assignment.code, mode="eval"))
                        if isinstance(node, ast.Name)
                    )
            lowered = _LoweredExpressionProgram(tuple(reversed(kept)), lowered.results)
        results = []
        for original, result in zip(program.results, lowered.results, strict=True):
            view = _matrix_view(original.node, self.sparse_shapes)
            code = result.code
            if view is not None:
                code = (
                    f"_NATIVE_BINDINGS.dense({view.path!r}, "
                    f"{code}, {view.transposed!r})"
                )
            results.append(_LoweredResult(result.target, code))
        return _LoweredExpressionProgram(lowered.assignments, tuple(results))


def _lower_native_program(
    plan: PyCompiledPlan,
    description: ModelDescription,
    settings: ModelSettings,
    canonical: CasadiGraph,
    *,
    analysis: _PythonPlanAnalysis | None = None,
    options: CompileOptions,
) -> tuple[CasadiGraph, _NativeResourcePlan | None]:
    """从 canonical 语义重建独立派生图，不修改其缓存和表示决策。"""
    from fly_ruler_core.codegen.python.analysis import _analyze_plan

    if analysis is None:
        analysis = _analyze_plan(plan, "casadi", prune_unused=options.prune_unused)
    if not analysis.resources.specs and not any(
        ref["size"] for ref in analysis.assets.literals.values()
    ):
        # Empty constants have identity but no bytes to bind or embed.
        return canonical, None
    from fly_ruler_core.codegen.options import CasadiOptions
    from fly_ruler_core.codegen.python.generator import _PythonModuleGenerator

    bindings = _NativeBindings(analysis.resources, analysis.assets, analysis.matrices)
    # Native resource arrays stay MX calls instead of scalarizing the arena in SX.
    # The canonical user-selected SX/MX graph and its public AD views are unchanged.
    native_analysis = replace(analysis, casadi=None)
    generator: _PythonModuleGenerator = _PythonModuleGenerator(
        "casadi",
        casadi=CasadiOptions(block_mode="mx"),
        native_bindings=bindings,
    )
    graph = generator.build_graph(
        plan,
        description,
        analysis.resources.payloads,
        dt=settings.dt,
        integrator=settings.integrator,
        so3_integrator=settings.so3_integrator,
        prune_unused=options.prune_unused,
        analysis=native_analysis,
    )
    return graph, bindings.plan
