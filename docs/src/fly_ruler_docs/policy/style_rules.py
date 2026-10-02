"""注释与正文的纯文本规范。

规则只依赖标准库，因此门禁可以在不加载源码的情况下检查一段文本。
依据见根 `CONTRIBUTING.md` 的 docstring 规范：正文用中文 Markdown，
section 关键字用英文 Google 风格，示例写成带语言标注的围栏代码块。
"""

from __future__ import annotations

import ast
import re

GOOGLE_SECTIONS: frozenset[str] = frozenset(
    {
        "Args",
        "Arguments",
        "Returns",
        "Raises",
        "Attributes",
        "Examples",
        "Example",
        "Yields",
        "Warns",
        "Warnings",
        "Note",
        "Notes",
        "Warning",
        "Other Parameters",
    }
)

SECTION_PATTERN = re.compile(r"^([A-Za-z][A-Za-z ]{1,24}):$", re.MULTILINE)

STYLE_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\.\.\s+[\w-]+::"), "RST 指令写法"),
    (re.compile(r"^\s*\w+::\s*$", re.MULTILINE), "RST 字面块写法"),
    (
        re.compile(r"^\s*:(param|type|returns?|rtype|raises)\b", re.MULTILINE),
        "RST 字段写法",
    ),
    (re.compile(r"^\s*-{3,}\s*$", re.MULTILINE), "numpy 风格下划线"),
)


def style_issues(text: str) -> list[str]:
    """Return the style problems of a docstring body."""
    issues = [label for pattern, label in STYLE_PATTERNS if pattern.search(text)]
    for match in SECTION_PATTERN.finditer(text):
        keyword = match.group(1)
        if keyword not in GOOGLE_SECTIONS:
            issues.append(f"未知 section 关键字 {keyword}:")
    return issues


def parses_as_python(code: str) -> str | None:
    """Return an error message when a code block does not parse as Python."""
    try:
        ast.parse(code)
    except SyntaxError as error:
        return f"示例代码无法解析：{error.msg}（第 {error.lineno} 行）"
    return None


def has_cjk(text: str) -> bool:
    """Return whether a text contains CJK characters."""
    return any("\u4e00" <= character <= "\u9fff" for character in text)
