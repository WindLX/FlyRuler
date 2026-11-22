"""Select cheap remote checks; full numerical regressions stay in local pre-commit."""

from __future__ import annotations

import argparse
import os
import subprocess
from pathlib import Path


def select_checks(paths: list[str]) -> dict[str, bool]:
    checks = dict.fromkeys(("python", "rust", "toolkit", "docs"), False)
    for path in paths:
        if path.startswith(("itemark-records/", ".agents/")) or path.endswith(
            "AGENTS.md"
        ):
            continue
        if path.startswith(".github/") or path in (
            "pyproject.toml",
            "uv.lock",
            "justfile",
        ):
            return dict.fromkeys(checks, True)
        if path.endswith(".py"):
            checks["python"] = True
        if path in (
            "models/fr_quad",
            "models/fr_f16",
            "models/fr_gtm",
            "packages/fly_ruler_proto",
            "packages/fly_stick",
            "packages/fly_ruler_ros2",
        ):
            checks["docs"] = True
            continue
        if path.startswith(
            (
                "packages/fly_ruler/graph/",
                "packages/fly_ruler/plot/",
                "packages/fly_ruler/ui/",
            )
        ):
            checks["toolkit"] = True
        elif path.startswith(
            ("docs/", "packages/fly_ruler/python/fly_ruler_docs/")
        ) or path.endswith(".md"):
            checks["docs"] = True
        elif path.startswith("packages/fly_ruler/rust/"):
            checks["rust"] = True
        elif path.startswith(("packages/", "models/")):
            checks["python"] = True
        else:
            return dict.fromkeys(checks, True)
    return checks


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="")
    parser.add_argument("--head", required=True)
    args = parser.parse_args()
    if not args.base or set(args.base) == {"0"}:
        checks = dict.fromkeys(("python", "rust", "toolkit", "docs"), True)
    else:
        paths = subprocess.check_output(
            ["git", "diff", "--name-only", "-z", args.base, args.head], text=True
        ).split("\0")
        paths = [path for path in paths if path]
        checks = select_checks(paths)
    output = "".join(
        f"{name}={str(enabled).lower()}\n" for name, enabled in checks.items()
    )
    print(output, end="")
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as destination:
        destination.write(output)


if __name__ == "__main__":
    main()
