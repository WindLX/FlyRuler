"""独立数值资产的 NPZ 文件编解码。"""

from collections.abc import Callable
from pathlib import Path
from typing import cast

import numpy as np
from numpy.typing import NDArray

from fly_ruler_core._filesystem import _filesystem_path
from fly_ruler_core.model.assets import AssetArrays, SourceAssets


def _read_assets(path: Path) -> SourceAssets:
    """索引资产键；按需读取数组，固定资源不提前复制到 Python。"""
    path = _filesystem_path(path)
    with np.load(path, allow_pickle=False) as archive:
        keys = tuple(archive.files)

    def read(key: str) -> NDArray[np.generic]:
        """每次请求独立打开归档，离开调用后释放句柄。"""
        with np.load(path, allow_pickle=False) as archive:
            return cast(NDArray[np.generic], archive[key])

    return SourceAssets._from_loader(keys, read)


def _write_assets(path: str | Path, arrays: AssetArrays) -> None:
    """把显式资产映射写入唯一的 NPZ 表示。"""
    if not arrays:
        return
    target = _filesystem_path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    save = cast(Callable[..., None], np.savez_compressed)
    save(target, **dict(arrays))
