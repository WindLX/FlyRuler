"""门禁工具的显式错误类型。

外部工具（prettier、示例解释器）缺失或调用失败时抛 `ToolUnavailableError`，
由 `cli.py` 统一翻成退出码 2，与「发现缺口」（1）和「通过」（0）区分开。
"""

from __future__ import annotations


class ToolUnavailableError(RuntimeError):
    """门禁依赖的外部工具缺失或调用失败。"""

    exit_code = 2
