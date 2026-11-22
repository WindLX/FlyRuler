"""API 参考收录的包清单与 griffe 加载。

清单是「哪些包进参考」的唯一定义，生成器与门禁都从这里取，
避免两处各维护一份包名与源码根。
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Final

from griffe import Alias, GriffeLoader, Module

from ..paths import FLY_RULER_SOURCE, REPO_ROOT

#: 每个条目是（导入名，docs/api 下的目录，源码搜索根）。
#: Graph/Plot 的 Python API 属于 std，文档阅读包单独收录，维护工具不作为用户 API 收录。
PACKAGES: Final[tuple[tuple[str, str, Path], ...]] = (
    ("fly_ruler_core", "core", FLY_RULER_SOURCE),
    ("fly_ruler_std", "std", FLY_RULER_SOURCE),
    ("fly_ruler_docs", "docs", FLY_RULER_SOURCE),
    ("fly_ruler_ros2", "ros2", REPO_ROOT / "packages" / "fly_ruler_ros2" / "python"),
    ("fr_quad", "quad", REPO_ROOT / "models" / "fr_quad" / "src"),
    ("fr_gtm", "gtm", REPO_ROOT / "models" / "fr_gtm" / "src"),
    ("fr_f16", "f16", REPO_ROOT / "models" / "fr_f16" / "src"),
    ("fr_evtol", "evtol", REPO_ROOT / "models" / "fr_evtol" / "src"),
    (
        "fly_ruler_proto_python",
        "proto",
        REPO_ROOT / "packages" / "fly_ruler_proto" / "bindings" / "python" / "src",
    ),
    ("fly_stick", "fly_stick", REPO_ROOT / "packages" / "fly_stick" / "src"),
)
PACKAGE_NAMES: Final[tuple[str, ...]] = tuple(package for package, _, _ in PACKAGES)
MODEL_PACKAGES: Final[frozenset[str]] = frozenset(
    {"fr_quad", "fr_gtm", "fr_f16", "fr_evtol"}
)


def all_source_roots() -> list[str]:
    """返回全部源码搜索根，供 griffe 解析跨包别名（例如模型包再导出标准块）。"""
    roots: list[str] = []
    for _, _, source in PACKAGES:
        text = str(source)
        if text not in roots:
            roots.append(text)
    return roots


def selected_packages(
    packages: Sequence[str] | None = None,
) -> tuple[tuple[str, str, Path], ...]:
    """Return selected package specs in canonical order; reject unknown names."""
    if packages is None:
        return PACKAGES
    requested = set(packages)
    unknown = requested.difference(PACKAGE_NAMES)
    if unknown:
        raise ValueError(f"unknown API package(s): {', '.join(sorted(unknown))}")
    return tuple(spec for spec in PACKAGES if spec[0] in requested)


def load_package_roots(packages: Sequence[str] | None = None) -> dict[str, Module]:
    """Load selected package roots with one cross-package Griffe loader.

    Search paths always include every configured source root so aliases can resolve
    across packages. Only selected roots are returned and explicitly loaded.
    """
    selected = selected_packages(packages)
    selected_names = {package for package, _, _ in selected}
    load_names = set(selected_names)
    if selected_names & MODEL_PACKAGES:
        load_names.update({"fly_ruler_core", "fly_ruler_std"})

    loader = GriffeLoader(
        search_paths=all_source_roots(),
        docstring_parser="google",
        allow_inspection=False,
    )
    roots: dict[str, Module] = {}
    for package, _, _ in selected_packages(tuple(load_names)):
        loaded = loader.load(package)
        root = loaded.target if isinstance(loaded, Alias) else loaded
        if not isinstance(root, Module):
            raise RuntimeError(f"{package} 的加载结果不是模块：{type(root).__name__}")
        roots[package] = root
    loader.resolve_aliases(implicit=False, external=None)
    return {package: roots[package] for package, _, _ in selected}
