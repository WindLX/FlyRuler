#!/usr/bin/env python3
"""Create a FlyRuler aircraft model from the bundled minimal template."""

from __future__ import annotations

import argparse
import re
import shutil
from pathlib import Path

_SLUG = re.compile(r"[a-z][a-z0-9_]*")


def parse_args() -> argparse.Namespace:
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


def validate_slug(name: str) -> str:
    if not _SLUG.fullmatch(name):
        raise ValueError("--name 必须匹配 [a-z][a-z0-9_]*")
    return name


def replace_tokens(destination: Path, *, package: str, title: str) -> None:
    values = {
        "__MODEL_PACKAGE__": package,
        "__MODEL_DISTRIBUTION__": package.replace("_", "-"),
        "__MODEL_TITLE__": title,
    }
    for path in destination.rglob("*"):
        if not path.is_file():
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
    args = parse_args()
    slug = validate_slug(args.name)
    destination = args.destination.resolve()
    if destination.exists():
        raise FileExistsError(f"目标目录已经存在：{destination}")

    template = Path(__file__).resolve().parent.parent / "assets" / "minimal-model"
    shutil.copytree(
        template,
        destination,
        ignore=shutil.ignore_patterns(
            "__pycache__", "*.pyc", ".pytest_cache", ".ruff_cache"
        ),
    )
    title = args.title or slug.replace("_", " ").title()
    replace_tokens(destination, package=f"fr_{slug}", title=title)
    print(f"created {destination}")


if __name__ == "__main__":
    main()
