"""FlyRuler 文档门禁共用的 docstring 规则。

`check_api_docs.py` 与 `check_docstrings.py` 都从这里取规则：RST 残留检测、
Google 风格 section 关键字、`Examples:` 代码块提取，以及已知缺口的基线文件读写。

规则依据（见根 `CONTRIBUTING.md` 的 docstring 规范）：
正文用中文 Markdown，section 关键字用英文 Google 风格，
示例写成带语言标注的围栏代码块。
"""

from __future__ import annotations

import ast
import re
from collections.abc import Iterable
from pathlib import Path

from griffe import Docstring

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

FENCE_PATTERN = re.compile(
    r"```(?P<language>[A-Za-z0-9+#-]*)\n(?P<code>.*?)```", re.DOTALL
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


def sections_of(docstring: Docstring | None) -> dict[str, object]:
    """Return the parsed Google sections of a docstring, keyed by kind."""
    if docstring is None:
        return {}
    return {section.kind.value: section.value for section in docstring.parsed}


def parameter_names(value: object) -> list[str]:
    """Return the parameter names documented in a parameters section."""
    return [str(getattr(item, "name", "")) for item in value]  # type: ignore[union-attr]


def attribute_names(value: object) -> list[str]:
    """Return the field names documented in an attributes section."""
    return [str(getattr(item, "name", "")) for item in value]  # type: ignore[union-attr]


def summary_of(docstring: Docstring | None) -> str:
    """Return the first line of a docstring."""
    if docstring is None:
        return ""
    for line in docstring.value.strip().splitlines():
        if line.strip():
            return line.strip()
    return ""


def example_blocks(value: object) -> tuple[list[str], list[str]]:
    """Return the fenced code blocks of an examples section and any fence problems."""
    blocks: list[str] = []
    problems: list[str] = []
    sections = value if isinstance(value, list) else []
    for _, content in sections:
        text = str(content)
        fences = FENCE_PATTERN.findall(text)
        if not fences:
            problems.append("示例缺少围栏代码块")
            continue
        for language, code in fences:
            if language.strip() == "":
                problems.append("示例代码块缺少语言标注")
            blocks.append(code)
    return blocks, problems


def parses_as_python(code: str) -> str | None:
    """Return an error message when a code block does not parse as Python."""
    try:
        ast.parse(code)
    except SyntaxError as error:
        return f"示例代码无法解析：{error.msg}（第 {error.lineno} 行）"
    return None


def load_baseline(path: Path) -> set[str]:
    """Read a baseline file of known gaps, ignoring comments and blank lines."""
    if not path.exists():
        return set()
    entries = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            entries.add(stripped)
    return entries


def write_baseline(path: Path, entries: Iterable[str], header: str) -> None:
    """Write a baseline file with an explanatory header."""
    lines = [f"# {header}", *sorted(set(entries))]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def covered(entries: set[str], key: str) -> bool:
    """Return whether a gap key is covered by the baseline.

    A key is `包|模块路径|对象名`；基线里写成 `包|模块路径` 时覆盖该模块的全部对象。
    """
    if key in entries:
        return True
    package, _, rest = key.partition("|")
    module, _, _ = rest.partition("|")
    if not module:
        return False
    return f"{package}|{module}" in entries
