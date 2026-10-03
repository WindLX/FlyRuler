"""从 Plot 的共享 TypeScript 声明生成脚本 API 参考。"""

from __future__ import annotations

import subprocess
from pathlib import Path

from ..errors import ToolUnavailableError
from ..paths import DOCS_ROOT, REPO_ROOT

PLOT_TYPES: Path = REPO_ROOT / "packages/fly_ruler/plot/src/types/index.ts"


def render_plot_reference(source: Path = PLOT_TYPES) -> str:
    """Render script-reachable TypeScript declarations and their JSDoc.

    Args:
        source: Plot 共享类型文件，测试可以提供临时源码。

    Returns:
        AST 生成的 Markdown，包含入口、字段及传递依赖。

    Raises:
        ToolUnavailableError: Deno/TypeScript 不可用或生成失败。
    """
    try:
        result = subprocess.run(
            [
                "deno",
                "run",
                "--allow-read",
                "--allow-env",
                str(DOCS_ROOT / "scripts/generate_plot_api.ts"),
                str(source),
            ],
            cwd=DOCS_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError as error:
        raise ToolUnavailableError(
            "Plot API 生成需要 Deno；文档依赖请执行 just setup。"
        ) from error
    if result.returncode != 0:
        raise ToolUnavailableError(f"Plot API 生成失败：{result.stderr.strip()}")
    return result.stdout.rstrip() + "\n"


def generate_plot_reference(out_root: Path) -> None:
    """Write the generated Plot script reference under the API root."""
    contents = render_plot_reference()
    target = out_root / "plot" / "index.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(contents, encoding="utf-8")
    print(f"plot: script types -> {target.relative_to(out_root.parent)}")
