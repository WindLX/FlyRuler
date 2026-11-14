"""文档工具共用的路径与解释器解析。

所有工具都从这里取仓库位置，不再各自拼 `parents[N]`。示例脚本需要装有
`fly_ruler` 的解释器，因此 `runtime_python()` 默认复用仓库根的 uv 工作区。
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

DOCS_ROOT: Path = Path(__file__).resolve().parents[2]
REPO_ROOT: Path = DOCS_ROOT.parent
EXAMPLES_DIR: Path = REPO_ROOT / "packages" / "fly_ruler" / "examples"
API_DIR: Path = DOCS_ROOT / "api"
FLY_RULER_SOURCE: Path = REPO_ROOT / "packages" / "fly_ruler" / "python"


def runtime_python() -> str:
    """返回执行文档示例的解释器路径。

    文档示例导入 `fly_ruler`，所以优先用仓库根的工作区虚拟环境；
    `FR_RUNTIME_PYTHON` 环境变量可以覆盖这一判断。

    Returns:
        解释器可执行文件的路径。

    Note:
        找不到仓库虚拟环境时退回当前解释器，此时示例能否运行取决于
        当前环境是否装了 `fly_ruler`。
    """
    override = os.environ.get("FR_RUNTIME_PYTHON")
    if override:
        return override
    for candidate in (
        REPO_ROOT / ".venv" / "bin" / "python",
        REPO_ROOT / ".venv" / "Scripts" / "python.exe",
    ):
        if candidate.is_file():
            return str(candidate)
    return sys.executable
