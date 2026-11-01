"""发行构建前检查 Graph 网页；Rust/Python 打包仍由 Maturin 完成。"""

from collections.abc import Mapping
from pathlib import Path
from typing import cast

import maturin
from maturin import (
    build_editable,
    get_requires_for_build_sdist,
    get_requires_for_build_wheel,
    prepare_metadata_for_build_editable,
    prepare_metadata_for_build_wheel,
)

__all__ = [
    "build_wheel",
    "build_sdist",
    "build_editable",
    "get_requires_for_build_sdist",
    "get_requires_for_build_wheel",
    "prepare_metadata_for_build_editable",
    "prepare_metadata_for_build_wheel",
]


def check_graph_assets() -> None:
    """拒绝构建缺少网页的发行包；editable开发安装不要求先构建网页。"""
    static = Path(__file__).parent / "python/fly_ruler_std/runtime/graph/_static"
    if not (static / "index.html").is_file() or not any(
        (static / "assets").glob("*.js")
    ):
        raise FileNotFoundError(
            "Graph web assets missing; run just build in packages/fly_ruler/graph"
        )


def build_wheel(
    wheel_directory: str,
    config_settings: Mapping[str, object] | None = None,
    metadata_directory: str | None = None,
) -> str:
    """检查网页后调用 Maturin 的标准 wheel 构建。"""
    check_graph_assets()
    return cast(
        str, maturin.build_wheel(wheel_directory, config_settings, metadata_directory)
    )


def build_sdist(
    sdist_directory: str, config_settings: Mapping[str, object] | None = None
) -> str:
    """sdist内包含网页，使用者重建wheel时无需Node。"""
    check_graph_assets()
    return cast(str, maturin.build_sdist(sdist_directory, config_settings))
