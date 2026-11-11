"""One host-side default resolver and row-major initial buffer packer."""

from __future__ import annotations

from collections.abc import Mapping

import numpy as np
from numpy.typing import NDArray

from .description import VariableSpaceDescription
from .payloads import PAYLOADS, AssetArrays


def resolve_defaults(
    defaults: Mapping[str, object], assets: AssetArrays
) -> dict[str, NDArray[np.float64]]:
    """Resolve explicit defaults without adding implicit manifold normalization."""
    return {
        path: np.asarray(PAYLOADS.resolve(value, assets=assets), dtype=np.float64)
        for path, value in defaults.items()
    }


def pack_initial(
    space: VariableSpaceDescription, defaults: Mapping[str, NDArray[np.float64]]
) -> NDArray[np.float64]:
    """Pack explicit values and zero-fill missing slices in the canonical layout."""
    values = np.zeros(space.total_size, dtype=np.float64)
    for info in space.infos:
        if info.path in defaults:
            values[info.slice] = defaults[info.path].reshape(info.size)
    return values
