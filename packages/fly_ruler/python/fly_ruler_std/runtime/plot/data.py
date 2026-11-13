"""原序XY范围查询、极值概览与原始样本精确读取。

按原始样本索引分桶，每桶保留x/y的最小与最大值，以及桶首尾。
取并集后按原索引输出，所以不会对非单调XY排序；非有限样本的连续段
保留一个断点及两侧样本，避免降采样跨越数据缺口。
"""

import numpy as np
from numpy.typing import NDArray

from .model import CurveData


def _indices(
    curve: CurveData, width: int, xmin: float | None, xmax: float | None
) -> tuple[NDArray[np.int64], NDArray[np.int64]]:
    """按像素宽度生成概览索引，放大到少量点时原样返回。"""
    x, y = curve.x, curve.y
    finite = np.isfinite(x) & np.isfinite(y)
    visible = finite.copy()
    if xmin is not None:
        visible &= x >= xmin
    if xmax is not None:
        visible &= x <= xmax
    # 跨过整个查看窗口的相邻线段也必须保留两端，不仅筛选窗口内的点。
    if xmin is not None or xmax is not None:
        lo = -np.inf if xmin is None else xmin
        hi = np.inf if xmax is None else xmax
        crossing = (
            finite[:-1]
            & finite[1:]
            & (np.minimum(x[:-1], x[1:]) <= hi)
            & (np.maximum(x[:-1], x[1:]) >= lo)
        )
        visible[:-1] |= crossing
        visible[1:] |= crossing
    selected = np.flatnonzero(visible)
    if not selected.size:
        return selected, np.empty(0, dtype=np.int64)
    # 保留可见片段间的断点，禁止连接被窗口过滤的远离片段。
    jumps = np.flatnonzero(np.diff(selected) > 1)
    gaps = selected[jumps] + 1
    if selected.size <= width * 6:
        return np.sort(np.concatenate((selected, gaps))), gaps
    parts = np.array_split(selected, min(width, selected.size))
    keep: list[int] = []
    for part in parts:
        keep.extend(
            (
                int(part[0]),
                int(part[-1]),
                int(part[np.argmin(x[part])]),
                int(part[np.argmax(x[part])]),
                int(part[np.argmin(y[part])]),
                int(part[np.argmax(y[part])]),
            )
        )
    # 缺口边缘必须保留，避免一个桶把短片段完整吞掉。
    edges = np.concatenate((selected[jumps], selected[jumps + 1], gaps))
    return np.unique(np.concatenate((np.asarray(keep, dtype=np.int64), edges))), gaps


def _display(
    curve: CurveData, width: int, xmin: float | None = None, xmax: float | None = None
) -> bytes:
    """返回小端float64交错(x,y)；断点统一编码为NaN对。"""
    chosen, gaps = _indices(curve, width, xmin, xmax)
    result = np.column_stack((curve.x[chosen], curve.y[chosen])).astype("<f8")
    invalid = ~np.isfinite(result).all(axis=1)
    result[invalid] = np.nan
    result[np.isin(chosen, gaps)] = np.nan
    return result.tobytes()


def _nearest(
    curve: CurveData, x: float, y: float | None = None
) -> dict[str, int | float]:
    """查询原始样本；给出y时使用当前XY坐标中的欧氏距离。"""
    valid = np.flatnonzero(np.isfinite(curve.x) & np.isfinite(curve.y))
    if not valid.size:
        raise ValueError("Curve has no finite samples")
    distance = np.abs(curve.x[valid] - x)
    if y is not None:
        distance = np.hypot(distance, curve.y[valid] - y)
    index = int(valid[np.argmin(distance)])
    return {"index": index, "x": float(curve.x[index]), "y": float(curve.y[index])}
