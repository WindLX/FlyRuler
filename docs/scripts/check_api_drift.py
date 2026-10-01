from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

DOCS_ROOT = Path(__file__).resolve().parents[1]


def compare_api_trees(
    expected: Path,
    generated: Path,
    *,
    manual_pages: frozenset[Path] = frozenset(),
) -> list[str]:
    """Return byte-level differences between checked-in and generated API pages."""
    expected_files = {
        path.relative_to(expected): path
        for path in expected.rglob("*")
        if path.is_file() and path.relative_to(expected) not in manual_pages
    }
    generated_files = {
        path.relative_to(generated): path
        for path in generated.rglob("*")
        if path.is_file() and path.relative_to(generated) not in manual_pages
    }
    differences = [
        f"missing generated page: {path}"
        for path in sorted(expected_files.keys() - generated_files.keys())
    ]
    differences += [
        f"unexpected generated page: {path}"
        for path in sorted(generated_files.keys() - expected_files.keys())
    ]
    differences += [
        f"page contents differ: {path}"
        for path in sorted(expected_files.keys() & generated_files.keys())
        if expected_files[path].read_bytes() != generated_files[path].read_bytes()
    ]
    return differences


def check_api_drift() -> int:
    with TemporaryDirectory() as temporary:
        generated = Path(temporary) / "api"
        subprocess.run(
            [
                sys.executable,
                "scripts/gen_api_reference.py",
                "--output",
                str(generated),
            ],
            cwd=DOCS_ROOT,
            check=True,
        )
        subprocess.run(
            [
                "pnpm",
                "exec",
                "prettier",
                "--write",
                "--prose-wrap",
                "never",
                str(generated),
            ],
            cwd=DOCS_ROOT,
            check=True,
            stdout=subprocess.DEVNULL,
        )
        differences = compare_api_trees(
            DOCS_ROOT / "api", generated, manual_pages=frozenset({Path("index.md")})
        )
    if differences:
        for difference in differences:
            print(difference, file=sys.stderr)
        print("api/ 与源码不一致：执行 just api 后提交生成结果", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(check_api_drift())
