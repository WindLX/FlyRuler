"""站点侧的外部工具调用：Markdown 格式化。

生成器与漂移校验都要把 `docs/api` 下的页面交给仓库固定的 prettier 配置，
这类「怎么格式化」的知识只在这里维护。
"""

from __future__ import annotations

import subprocess
from collections.abc import Sequence
from pathlib import Path

from .errors import ToolUnavailableError
from .paths import DOCS_ROOT

PRETTIER_ARGUMENTS: tuple[str, ...] = (
    "pnpm",
    "exec",
    "prettier",
    "--prose-wrap",
    "never",
)


def prettier_write(targets: Sequence[Path]) -> None:
    """用仓库的 prettier 配置就地格式化文件或目录。

    Args:
        targets: 要格式化的文件或目录路径。

    Raises:
        ToolUnavailableError: `pnpm exec prettier` 不可用或格式化失败。
    """
    command = [*PRETTIER_ARGUMENTS, "--write", *(str(target) for target in targets)]
    result = subprocess.run(
        command,
        cwd=DOCS_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise ToolUnavailableError(
            f"prettier 格式化失败（退出码 {result.returncode}）：{detail}\n"
            f"请先在 {DOCS_ROOT} 执行 just setup 安装前端依赖。"
        )
