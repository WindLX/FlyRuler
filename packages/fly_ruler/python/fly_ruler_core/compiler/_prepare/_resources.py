"""将源资源准备为确定数学表示，资产归模型程序。"""

from collections.abc import Mapping, Sequence
from typing import Literal, cast

import numpy as np

from fly_ruler_core._core import PyCompiledPlan
from fly_ruler_core.model.assets import _PAYLOADS, SourceAssets, _encode_array
from fly_ruler_core.model.resources import PreparedResources

_RESOURCE_PREPARATION_VERSION = 1


def _prepare_resources(
    plan: PyCompiledPlan, source: SourceAssets
) -> tuple[PreparedResources, SourceAssets]:
    """完整准备全部资源，不以某个目标的活根裁剪源资产。"""
    payloads = {
        path: dict(cast(Mapping[str, object], resource["data"]))
        for path, resource in plan.resources.items()
    }
    arrays = dict(source)
    for path, data in payloads.items():
        if data.get("method") != "cubic":
            continue
        from ._interpolation import _prepare_cubic

        grids = [
            np.asarray(_PAYLOADS.resolve(g, assets=source), dtype=np.float64)
            for g in cast(Sequence[object], data["grid_points"])
        ]
        values = np.asarray(
            _PAYLOADS.resolve(data["values"], assets=source), dtype=np.float64
        )
        cubic = _prepare_cubic(
            grids,
            values,
            extrapolation=cast(Literal["polynomial", "linear"], data["extrapolation"]),
        )
        prepared: dict[str, object] = {}
        # 规范数学数组固定外置；声明编码策略只控制源快照。
        for name, entries in (
            ("coefficients", (cubic.coefficients,)),
            ("breaks", cubic.breaks),
            ("basis", cubic.basis),
            ("knots", cubic.knots),
            ("spline_coefficients", (cubic.spline_coefficients,)),
        ):
            refs = []
            for axis, value in enumerate(entries):
                ref = _encode_array(
                    value,
                    kind="prepared-resource",
                    path=path,
                    role=f"{name}_{axis}",
                    external=True,
                )
                arrays[ref["asset_key"]] = value
                refs.append(ref)
            prepared[name] = (
                refs[0] if name in {"coefficients", "spline_coefficients"} else refs
            )
        data["prepared"] = prepared
    return PreparedResources(payloads), SourceAssets(arrays)
