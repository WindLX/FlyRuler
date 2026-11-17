"""Native 固定资源布局：数值只作函数输入，不进入 CasADi 常量图。

网格轴按声明顺序，节点间第一网格轴变化最快，通道连续。
多维 linear 显式收缩各轴权重，保留胞内混合导数；cubic 使用相同
not-a-knot 系数的局部四点张量积。整数定位与固定资源不参与查询 AD。
"""

import json
import shutil
import zipfile
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import product
from math import prod
from pathlib import Path
from typing import Literal

import casadi as ca
import numpy as np
from numpy.typing import ArrayLike, NDArray

from fly_ruler_core.model.assets import _PAYLOADS

_RESOURCE_ABI_VERSION = 1
_RESOURCE_LAYOUT_VERSION = 1


@dataclass(frozen=True)
class _NativeResourceEntry:
    """一个连续消费视图；offset/count 的单位为 float64 元素。"""

    path: str
    role: str
    shape: tuple[int, ...]
    offset: int
    count: int
    source_assets: tuple[str, ...] = ()

    def metadata(self) -> dict[str, object]:
        """投影资源来源、角色、逻辑形状及连续存储偏移，供部署描述和加载核对。"""
        return {
            "path": self.path,
            "source_assets": self.source_assets,
            "role": self.role,
            "shape": self.shape,
            "offset": self.offset,
            "count": self.count,
            "dtype": "<f8",
            "storage_order": "C",
            "alignment": 64,
        }


class _NativeResourcePlan:
    """构图时收集消费布局；冻结后交给两种部署 adapter。"""

    def __init__(self) -> None:
        """建立本次目标独有的资源登记表；封口前不允许消费最终符号布局。"""
        self.entries: list[_NativeResourceEntry] = []
        self._arrays: list[NDArray[np.float64]] = []
        self._size = 0
        self._symbol = ca.MX.sym("native_resources", 0)
        self._sealed = False

    def add(
        self, path: str, role: str, values: ArrayLike, *, source: object = None
    ) -> _NativeResourceEntry:
        """收集已准备的数值布局，不执行拟合或运行期结构提取。"""
        if self._sealed:
            raise RuntimeError("Native resource layout is already sealed")
        if any(e.path == path and e.role == role for e in self.entries):
            raise ValueError(f"Duplicate native resource view: {path}/{role}")
        array = np.asarray(values, dtype="<f8")
        offset = (self._size + 7) // 8 * 8
        entry = _NativeResourceEntry(
            path,
            role,
            array.shape,
            offset,
            array.size,
            tuple(sorted(_PAYLOADS.references(source))),
        )
        self.entries.append(entry)
        self._arrays.append(np.ascontiguousarray(array).reshape(-1))
        self._size = offset + array.size
        return entry

    def copy_unsealed(self) -> "_NativeResourcePlan":
        """复制存储布局以追加工程初值，既有内核的资源前缀和符号不变。

        原图继续读取原前缀，新增条目仅供包装层初始化；不修改已生成的数学图。
        """
        result = _NativeResourcePlan()
        result.entries = list(self.entries)
        result._arrays = list(self._arrays)
        result._size = self._size
        return result

    def seal(self) -> None:
        """确定不可再增长的低层输入尺寸。"""
        if not self._sealed:
            self._symbol = ca.MX.sym("native_resources", self._size)
            self._sealed = True

    @property
    def symbol(self) -> ca.MX:
        """只在布局封口后返回完整资源符号输入，防止生成器引用尚会改变的维数。"""
        if not self._sealed:
            raise RuntimeError(
                "Seal native resource layout before constructing kernels"
            )
        return self._symbol

    def view(self, entry: _NativeResourceEntry) -> ca.MX:
        """按已登记元素偏移取得共享资源符号切片，不复制资源数值。"""
        return self.symbol[entry.offset : entry.offset + entry.count]

    def array(self) -> NDArray[np.float64]:
        """仅构建/归档使用；运行资源归 C++ 所有。"""
        result = np.zeros(self._size, dtype="<f8")
        for entry, values in zip(self.entries, self._arrays, strict=True):
            result[entry.offset : entry.offset + entry.count] = values
        return result

    def metadata(self) -> dict[str, object]:
        """交付资源协议版本、排列规则与条目描述，不包含运行工作区。"""
        return {
            "abi_version": _RESOURCE_ABI_VERSION,
            "layout_version": _RESOURCE_LAYOUT_VERSION,
            "adapter_version": 2,
            "node_order": "first_grid_axis_fastest_contiguous_channels",
            "dtype": "<f8",
            "count": self._size,
            "entries": [entry.metadata() for entry in self.entries],
        }

    def write(
        self,
        directory: Path,
        *,
        identity: str,
        mode: Literal["external_npz", "embedded"],
    ) -> None:
        """只输出所选模式的数据，身份来自既有 artifact 内容键。"""
        if not self._sealed:
            raise RuntimeError("Cannot emit unsealed native resource layout")
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "native_resources.json").write_text(
            json.dumps(
                self.metadata() | {"identity": identity, "resource_mode": mode},
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        values = self.array()
        if mode == "external_npz":
            np.savez_compressed(
                directory / "native_resources.npz",
                values=values,
                identity=np.frombuffer(identity.encode("ascii"), dtype=np.uint8),
            )
        elif mode == "embedded":
            (directory / "native_resources.bin").write_bytes(values.tobytes())
        else:
            raise ValueError(f"Unknown native resource mode: {mode}")


@dataclass(frozen=True)
class _NativeInterpolationLayout:
    """一个表的视图；linear 为节点，cubic 为已拟合系数。"""

    grids: tuple[_NativeResourceEntry, ...]
    values: _NativeResourceEntry
    shape: tuple[int, ...]
    n_out: int
    basis: tuple[_NativeResourceEntry, ...] = ()


def _add_interpolation(
    plan: _NativeResourcePlan,
    path: str,
    grids: Sequence[ArrayLike],
    values: ArrayLike,
    *,
    basis: Sequence[ArrayLike] = (),
    grid_sources: Sequence[object] = (),
    value_source: object = None,
    basis_sources: Sequence[object] = (),
) -> _NativeInterpolationLayout:
    """准备函数输入布局；cubic 的 grids 传 breaks，basis 传原基函数系数。"""
    arrays = tuple(np.asarray(g, dtype=np.float64).reshape(-1) for g in grids)
    table = np.asarray(values, dtype=np.float64)
    dimensions = len(arrays)
    shape = tuple(table.shape[:dimensions])
    n_out = int(prod(table.shape[dimensions:]))
    grid_entries = tuple(
        plan.add(path, f"grid_{i}", g, source=grid_sources[i] if grid_sources else None)
        for i, g in enumerate(arrays)
    )
    # First grid axis varies fastest; each node stores all output channels.
    node_values = table.reshape((*shape, n_out)).reshape((-1, n_out), order="F")
    value_entry = plan.add(
        path, "coefficients" if basis else "nodes", node_values, source=value_source
    )
    basis_entries = tuple(
        plan.add(
            path, f"basis_{i}", b, source=basis_sources[i] if basis_sources else None
        )
        for i, b in enumerate(basis)
    )
    return _NativeInterpolationLayout(
        grid_entries,
        value_entry,
        shape,
        n_out,
        basis_entries,
    )


def _build_interpolation(
    name: str,
    plan: _NativeResourcePlan,
    layout: _NativeInterpolationLayout,
) -> ca.Function:
    """同一数值内核显式接收 q 和只读资源；不捕获表值常量。"""
    q = ca.MX.sym("q", len(layout.grids))
    if len(layout.grids) == 1 and not layout.basis:
        grid = layout.grids[0]
        table = ca.interpolant(name + "_nodes", "linear", [grid.count], layout.n_out)
        return ca.Function(
            name,
            [q, plan.symbol],
            [table(q, plan.view(grid), plan.view(layout.values))],
            {"never_inline": True, "is_diff_in": [True, False]},
        )
    starts: list[ca.MX] = []
    weights: list[list[ca.MX]] = []
    for axis, grid in enumerate(layout.grids):
        nodes = plan.view(grid)
        # low() selects the right cell at knots and clamps to the end cells.
        # Its query derivative is zero; all coordinate derivatives remain in u.
        index = ca.low(nodes, q[axis], {"lookup_mode": "binary"})
        u = (q[axis] - nodes[index]) / (nodes[index + 1] - nodes[index])
        if not layout.basis:
            weights.append([1 - u, u])
            starts.append(index)
            continue
        basis = layout.basis[axis]
        polynomials = plan.view(basis)
        # Dynamic scalar gathers keep the selection independent of q AD;
        # derivatives arise from the local normalized coordinate and Horner.
        weights.append(
            [
                (
                    (
                        polynomials[16 * index + 4 * j + 3] * u
                        + polynomials[16 * index + 4 * j + 2]
                    )
                    * u
                    + polynomials[16 * index + 4 * j + 1]
                )
                * u
                + polynomials[16 * index + 4 * j]
                for j in range(4)
            ]
        )
        starts.append(index)
    coefficients = plan.view(layout.values)
    result = ca.MX.zeros(layout.n_out, 1)
    support = 4 if layout.basis else 2
    first_weights = ca.vertcat(*weights[0])
    for corner in product(range(support), repeat=len(starts) - 1):
        offset = starts[0] + sum(
            (starts[i] + corner[i - 1]) * prod(layout.shape[:i])
            for i in range(1, len(starts))
        )
        # Contiguous dynamic slice lowers to a pointer offset, not an index
        # vector, a copied table, or an interpolant which reads two neighbours.
        block = coefficients.get_nz(
            False, ca.Slice(0, support * layout.n_out), offset * layout.n_out
        )
        value = ca.mtimes(ca.reshape(block, layout.n_out, support), first_weights)
        result += value * prod(weights[i + 1][j] for i, j in enumerate(corner))
    return ca.Function(
        name,
        [q, plan.symbol],
        [result],
        {"never_inline": True, "is_diff_in": [True, False]},
    )


def _emit_resource_adapter(
    plan: _NativeResourcePlan,
    directory: Path,
    *,
    identity: str,
    mode: Literal["external_npz", "embedded"],
) -> Path:
    """交付可离线重建的 C++ adapter；内嵌工程不含 ZIP 依赖。"""
    if not identity.isidentifier() or not identity.isascii():
        raise ValueError(
            "Native resource identity must be a nonempty artifact identifier"
        )
    if mode not in ("external_npz", "embedded"):
        raise ValueError(f"Unknown native resource mode: {mode}")
    output = directory / "resources" / identity
    plan.write(output, identity=identity, mode=mode)
    templates = Path(__file__).parent / "templates" / "native_resources"
    for name in ("native_resources.hpp", "native_resources.cpp", "resources.cmake"):
        text = (templates / name).read_text(encoding="utf-8")
        text = text.replace(
            "FLYRULER_RESOURCE_NAMESPACE", f"flyruler::generated::r_{identity}"
        ).replace("FLYRULER_RESOURCE_FUNCTION", f"fr_{identity}_resources")
        text = text.replace("FLYRULER_RESOURCE_MODE", mode)
        (output / name).write_text(text, encoding="utf-8")
    header = [
        "#pragma once",
        "#include <cstddef>",
        "#include <cstdint>",
        f"namespace flyruler::generated::r_{identity} {{",
        f"inline constexpr std::size_t FR_RESOURCE_COUNT = {plan.symbol.numel()};",
        f'inline constexpr char FR_RESOURCE_IDENTITY[] = "{identity}";',
        f"#define FR_RESOURCE_DATA_START fr_resource_{identity}_start",
        f"#define FR_RESOURCE_DATA_END fr_resource_{identity}_end",
    ]
    if mode == "external_npz":
        shutil.copytree(templates / "vendor", output / "vendor", dirs_exist_ok=True)
        names = (templates / "miniz_symbols.txt").read_text().splitlines()
        (output / "miniz_bindings.h").write_text(
            "#pragma once\n"
            + "".join(f"#define {name} fr_{identity}_{name}\n" for name in names),
            encoding="utf-8",
        )
        for name in ("miniz", "miniz_zip", "miniz_tinfl"):
            (output / f"{name}.c").write_text(
                f'#include "miniz_bindings.h"\n#include "vendor/miniz/{name}.c"\n',
                encoding="utf-8",
            )
        with zipfile.ZipFile(output / "native_resources.npz") as archive:
            for name, symbol in (
                ("values.npy", "VALUES"),
                ("identity.npy", "IDENTITY"),
            ):
                with archive.open(name) as stream:
                    prefix = stream.read(10)
                    if prefix[:8] != b"\x93NUMPY\x01\x00":
                        raise ValueError("Native writer requires numeric NPY v1")
                    npy_header = prefix + stream.read(
                        int.from_bytes(prefix[8:], "little")
                    )
                header.extend(
                    [
                        f"inline constexpr unsigned char FR_{symbol}_HEADER[] = {{"
                        + ",".join(str(b) for b in npy_header)
                        + "};",
                        f"inline constexpr std::uint32_t FR_{symbol}_CRC = "
                        f"{archive.getinfo(name).CRC}u;",
                    ]
                )
    header.append("}")
    (output / "native_resources_config.hpp").write_text(
        "\n".join(header) + "\n", encoding="utf-8"
    )
    (output / "native_resources_config.cmake").write_text(
        f'set(FR_RESOURCE_SYMBOL "fr_resource_{identity}")\n', encoding="utf-8"
    )
    with zipfile.ZipFile(
        directory / "native_resources.zip", "w", compression=zipfile.ZIP_STORED
    ) as archive:
        for file in sorted(output.rglob("*")):
            if file.is_file():
                archive.write(file, file.relative_to(directory))
    return output


def _build_linear_matrix_product(
    name: str,
    plan: _NativeResourcePlan,
    layout: _NativeInterpolationLayout,
    shape: tuple[int, int],
    row_offsets: _NativeResourceEntry,
    *,
    pointers: NDArray[np.int64] | None = None,
    columns: _NativeResourceEntry | None = None,
    strategy: Literal["node_products", "row_interpolation"] = "node_products",
) -> ca.Function:
    """将一维 linear 表与向量消费组合成逐行核，不物化整张查询矩阵。

    两种核共用右胞定位、原始节点和只读输入；AD 由同一 CasADi 表达式产生。
    node_products 先求两个节点的行点积，row_interpolation 只物化一行系数。
    消费装配内联，避免调用方按解释执行的资源区大小预留 scratch；短行核保留边界。
    """
    if len(layout.grids) != 1 or layout.basis:
        raise ValueError("Fused matrix products require a one-dimensional linear table")
    m, n = shape
    q = ca.MX.sym("q")
    right = ca.MX.sym("right", n)
    arena = plan.symbol
    grid = plan.view(layout.grids[0])
    cell = ca.low(grid, q, {"lookup_mode": "binary"})
    weight = (q - grid[cell]) / (grid[cell + 1] - grid[cell])
    row_functions: dict[int, ca.Function] = {}
    block_functions: dict[tuple[int, ...], ca.Function] = {}
    parts: list[ca.MX] = []
    # A fixed small tile bounds both symbolic assembly and per-call scratch.
    # It is an implementation constant, not a payload threshold or user option.
    for begin in range(0, m, 32):
        end = min(begin + 32, m)
        counts = tuple(
            n if pointers is None else int(pointers[row + 1] - pointers[row])
            for row in range(begin, end)
        )
        extent = sum(counts)
        if extent == 0:
            parts.append(ca.MX.zeros(end - begin))
            continue
        if counts not in block_functions:
            w = ca.MX.sym("weight")
            rhs = ca.MX.sym("rhs", n)
            left = ca.MX.sym("native_resources_left", extent)
            upper = ca.MX.sym("native_resources_upper", extent)
            indices = ca.MX.sym("native_resources_columns", extent)
            rows: list[ca.MX] = []
            start = 0
            for count in counts:
                if count == 0:
                    rows.append(ca.MX(0))
                    continue
                if count not in row_functions:
                    row_weight = ca.MX.sym("weight")
                    row_rhs = ca.MX.sym("rhs", count)
                    row_left = ca.MX.sym("native_resources_left", count)
                    row_upper = ca.MX.sym("native_resources_upper", count)
                    if strategy == "node_products":
                        value = (1 - row_weight) * ca.dot(
                            row_left, row_rhs
                        ) + row_weight * ca.dot(row_upper, row_rhs)
                    elif strategy == "row_interpolation":
                        value = ca.dot(
                            (1 - row_weight) * row_left + row_weight * row_upper,
                            row_rhs,
                        )
                    else:
                        raise ValueError(f"Unknown matrix product strategy: {strategy}")
                    row_functions[count] = ca.Function(
                        f"{name}_row_{count}",
                        [row_weight, row_rhs, row_left, row_upper],
                        [value],
                        [
                            "weight",
                            "rhs",
                            "native_resources_left",
                            "native_resources_upper",
                        ],
                        ["y"],
                        {
                            "never_inline": True,
                            "is_diff_in": [True, True, False, False],
                        },
                    )
                stop = start + count
                values = rhs if columns is None else rhs[indices[start:stop]]
                rows.append(
                    row_functions[count](w, values, left[start:stop], upper[start:stop])
                )
                start = stop
            arguments = [
                w,
                rhs,
                left,
                upper,
                *([indices] if columns is not None else []),
            ]
            names = [
                "weight",
                "rhs",
                "native_resources_left",
                "native_resources_upper",
                *(["native_resources_columns"] if columns is not None else []),
            ]
            block_functions[counts] = ca.Function(
                f"{name}_block_{len(block_functions)}",
                arguments,
                [ca.vertcat(*rows)],
                names,
                ["y"],
                {
                    "never_inline": True,
                    "is_diff_in": [
                        True,
                        True,
                        False,
                        False,
                        *([False] if columns is not None else []),
                    ],
                },
            )
        resource_start = plan.view(row_offsets)[begin]
        offsets = ca.Slice(0, extent)
        left_block = arena.get_nz(
            False, offsets, layout.values.offset + cell * layout.n_out + resource_start
        )
        upper_block = arena.get_nz(
            False,
            offsets,
            layout.values.offset + (cell + 1) * layout.n_out + resource_start,
        )
        arguments = [weight, right, left_block, upper_block]
        if columns is not None:
            arguments.append(
                arena.get_nz(False, offsets, columns.offset + resource_start)
            )
        parts.append(block_functions[counts](*arguments))
    result = ca.vertcat(*parts) if parts else ca.MX.zeros(0)
    return ca.Function(
        name,
        [q, right, arena],
        [result],
        {"always_inline": True, "is_diff_in": [True, True, False]},
    )
