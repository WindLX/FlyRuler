"""API 参考收录的包清单与 griffe 加载。

清单是「哪些包进参考」的唯一定义，生成器与门禁都从这里取，
避免两处各维护一份包名与源码根。
"""

from __future__ import annotations

from pathlib import Path
from typing import Final

from griffe import Alias, GriffeLoader, Module

from ..paths import FLY_RULER_SOURCE, REPO_ROOT

#: 每个条目是（导入名，docs/api 下的目录，源码搜索根）。
#: graph、plot、docs 是 Deno/TypeScript 程序，没有 Python 导入名，不在此列。
PACKAGES: Final[tuple[tuple[str, str, Path], ...]] = (
    ("fly_ruler_core", "core", FLY_RULER_SOURCE),
    ("fly_ruler_std", "std", FLY_RULER_SOURCE),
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


def all_source_roots() -> list[str]:
    """返回全部源码搜索根，供 griffe 解析跨包别名（例如模型包再导出标准块）。"""
    roots: list[str] = []
    for _, _, source in PACKAGES:
        text = str(source)
        if text not in roots:
            roots.append(text)
    return roots


def load_package_roots() -> dict[str, Module]:
    """一次加载全部包，返回导入名到根模块的映射。

    模型包会再导出 `fly_ruler_std` 的对象，共用一个 `GriffeLoader` 才能解析这些别名。
    """
    loader = GriffeLoader(
        search_paths=all_source_roots(),
        docstring_parser="google",
        allow_inspection=False,
    )
    roots: dict[str, Module] = {}
    for package, _, _ in PACKAGES:
        loaded = loader.load(package)
        root = loaded.target if isinstance(loaded, Alias) else loaded
        if not isinstance(root, Module):
            raise RuntimeError(f"{package} 的加载结果不是模块：{type(root).__name__}")
        roots[package] = root
    loader.resolve_aliases(implicit=False, external=None)
    return roots
