#!/usr/bin/env python3
"""Create a FlyRuler aircraft model from the bundled minimal template."""

from __future__ import annotations

import argparse
import re
import shutil
from pathlib import Path

_SLUG = re.compile(r"[a-z][a-z0-9_]*")


def _parse_args() -> argparse.Namespace:
    """读取新独立模型的名称、标题和输出位置。"""
    parser = argparse.ArgumentParser(
        description="从内置最小模板创建 FlyRuler 飞行器模型项目。"
    )
    parser.add_argument(
        "--name", required=True, help="飞行器小写标识，例如 trainer 或 fixed_wing"
    )
    parser.add_argument("--title", help="可读项目标题；默认根据 --name 生成")
    parser.add_argument(
        "--destination",
        required=True,
        type=Path,
        help="新项目目录；目标必须不存在",
    )
    return parser.parse_args()


def _validate_slug(name: str) -> str:
    """包名使用小写 Python 标识符片段。"""
    if not _SLUG.fullmatch(name):
        raise ValueError("--name 必须匹配 [a-z][a-z0-9_]*")
    return name


def _replace_tokens(destination: Path, *, package: str, title: str) -> None:
    """只替换文本模板，资源二进制保持原字节；最后重命名包目录。"""
    values = {
        "__MODEL_PACKAGE__": package,
        "__MODEL_DISTRIBUTION__": package.replace("_", "-"),
        "__MODEL_TITLE__": title,
    }
    for path in destination.rglob("*"):
        if not path.is_file() or (
            path.suffix not in {".py", ".toml", ".md", ".yaml", ".yml"}
            and path.name not in {"justfile", ".gitignore", "py.typed"}
        ):
            continue
        content = path.read_text(encoding="utf-8")
        for token, replacement in values.items():
            content = content.replace(token, replacement)
        path.write_text(content, encoding="utf-8")
    for path in sorted(
        destination.rglob("*"), key=lambda item: len(item.parts), reverse=True
    ):
        if "__MODEL_PACKAGE__" in path.name:
            path.rename(path.with_name(path.name.replace("__MODEL_PACKAGE__", package)))


def main() -> None:
    """生成新目录，不覆盖既有项目，也不修改父工作区。"""
    args = _parse_args()
    slug = _validate_slug(args.name)
    destination = args.destination.resolve()
    if destination.exists():
        raise FileExistsError(f"目标目录已经存在：{destination}")

    template = Path(__file__).resolve().parent.parent / "assets" / "minimal-model"
    shutil.copytree(
        template,
        destination,
        ignore=shutil.ignore_patterns(
            "__pycache__",
            "*.pyc",
            ".pytest_cache",
            ".ruff_cache",
            ".mypy_cache",
            ".venv",
        ),
    )
    title = args.title or slug.replace("_", " ").title()
    _replace_tokens(destination, package=f"fr_{slug}", title=title)
    print(f"created {destination}")


if __name__ == "__main__":
    main()
