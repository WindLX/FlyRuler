"""执行正式页面引用的 core/std 教学源。

约定：`packages/fly_ruler/examples` 是 core/std 片段来源，每个被引用的脚本接受
`--output <目录>` 参数，把运行产物写进该目录，并在失败时以非零码退出。
每次运行使用独立的临时目录，脚本之间互不影响。

脚本用 `paths.runtime_python()` 解析出的解释器执行：默认是仓库根工作区的
虚拟环境（示例依赖 core、std 与模型包），可用 `FR_RUNTIME_PYTHON` 覆盖。

由 `fr-docs-dev snippets [片段]` 调用。
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from ..errors import ToolUnavailableError
from ..paths import DOCS_ROOT, EXAMPLES_DIR, REPO_ROOT, runtime_python


def examples(pattern: str | None) -> list[Path]:
    """收集正式页面直接引用的 Python 教学源，避免执行工具模块和旧专题。"""
    referenced: set[Path] = set()
    for section in ("start", "guide", "dev", "examples", "reference"):
        for page in (DOCS_ROOT / section).rglob("*.md"):
            for source in re.findall(r"^<<<\s+@/([^\s#{]+)", page.read_text(), re.M):
                path = (DOCS_ROOT / source).resolve()
                if path.suffix == ".py" and path.is_relative_to(EXAMPLES_DIR):
                    referenced.add(path)
    scripts = sorted(referenced)
    if pattern:
        scripts = [
            path for path in scripts if pattern in str(path.relative_to(EXAMPLES_DIR))
        ]
    return scripts


def run(pattern: str | None = None) -> int:
    """Run every example script and report the result.

    Args:
        pattern: 只运行相对路径里含该片段的脚本；`None` 表示全部运行。

    Returns:
        0 表示全部通过，1 表示有脚本失败或没有匹配的示例。

    Raises:
        ToolUnavailableError: 解析出的解释器不存在。
    """
    interpreter = runtime_python()
    if not Path(interpreter).is_file():
        raise ToolUnavailableError(
            f"示例解释器不存在：{interpreter}（可用 FR_RUNTIME_PYTHON 指定）"
        )
    scripts = examples(pattern)
    if not scripts:
        print(f"没有找到示例脚本：{EXAMPLES_DIR}", file=sys.stderr)
        return 1
    environment = os.environ | {"JAX_PLATFORMS": "cpu", "JAX_ENABLE_X64": "true"}
    failures: list[str] = []
    for script in scripts:
        relative = script.relative_to(REPO_ROOT)
        with TemporaryDirectory(prefix="flyruler-docs-") as directory:
            result = subprocess.run(
                [interpreter, str(script), "--output", directory],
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
