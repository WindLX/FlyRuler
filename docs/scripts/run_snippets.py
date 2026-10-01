"""执行 `docs/examples` 下的全部示例脚本。

约定：`docs/examples/**/*.py` 是文档片段的唯一来源，每个脚本必须接受
`--output <目录>` 参数，把运行产物写进该目录，并在失败时以非零码退出。
每次运行使用独立的临时目录，脚本之间互不影响。

用法：

    .venv/bin/python docs/scripts/run_snippets.py            # 全部执行
    .venv/bin/python docs/scripts/run_snippets.py 名字片段   # 只执行匹配的脚本
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "docs" / "examples"


def examples(pattern: str | None) -> list[Path]:
    """Return the example scripts to run, in a stable order."""
    scripts = sorted(path for path in EXAMPLES.rglob("*.py") if path.is_file())
    if pattern:
        scripts = [
            path for path in scripts if pattern in str(path.relative_to(EXAMPLES))
        ]
    return scripts


def main() -> int:
    """Run every example script and report the result."""
    pattern = sys.argv[1] if len(sys.argv) > 1 else None
    scripts = examples(pattern)
    if not scripts:
        print(f"没有找到示例脚本：{EXAMPLES}", file=sys.stderr)
        return 1
    environment = os.environ | {"JAX_PLATFORMS": "cpu", "JAX_ENABLE_X64": "true"}
    failures: list[str] = []
    for script in scripts:
        relative = script.relative_to(ROOT)
        with TemporaryDirectory(prefix="flyruler-docs-") as directory:
            result = subprocess.run(
                [sys.executable, str(script), "--output", directory],
                env=environment,
                check=False,
            )
        if result.returncode == 0:
            print(f"通过 {relative}")
        else:
            print(f"失败 {relative}（退出码 {result.returncode}）", file=sys.stderr)
            failures.append(str(relative))
    print(f"示例脚本 {len(scripts)} 个，失败 {len(failures)} 个")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
