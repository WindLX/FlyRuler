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
        description="Create a FlyRuler aircraft-model repository."
    )
    parser.add_argument(
        "--name", required=True, help="Aircraft slug, for example trainer"
    )
    parser.add_argument("--title", help="Human-readable title; defaults from --name")
    parser.add_argument(
        "--destination",
        required=True,
        type=Path,
        help="New, non-existent model repository directory",
    )
    return parser.parse_args()


def validate_slug(name: str) -> str:
    if not _SLUG.fullmatch(name):
        raise ValueError("--name must match [a-z][a-z0-9_]*")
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
        raise FileExistsError(f"destination already exists: {destination}")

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
