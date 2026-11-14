"""渲染 API 参考时读取 docstring 的共用形状。

把 griffe 解析出的 Google section 收敛成渲染层与门禁层都直接可用的形状，
避免两处各自解释 `docstring.parsed`。
"""

from __future__ import annotations

import re

from griffe import (
    Docstring,
    DocstringSection,
    DocstringSectionAttributes,
    DocstringSectionExamples,
    DocstringSectionParameters,
)

FENCE_PATTERN = re.compile(
    r"```(?P<language>[A-Za-z0-9+#-]*)\n(?P<code>.*?)```", re.DOTALL
)


def sections_of(docstring: Docstring | None) -> dict[str, DocstringSection]:
    """Return the parsed Google sections of a docstring, keyed by kind."""
    if docstring is None:
        return {}
    return {section.kind.value: section for section in docstring.parsed}


def parameter_names(section: DocstringSectionParameters) -> list[str]:
    """Return the parameter names documented in a parameters section."""
    return [parameter.name for parameter in section.value]


def attribute_names(section: DocstringSectionAttributes) -> list[str]:
    """Return the field names documented in an attributes section."""
    return [attribute.name for attribute in section.value]


def summary_of(docstring: Docstring | None) -> str:
    """Return the first line of a docstring."""
    if docstring is None:
        return ""
    for line in docstring.value.strip().splitlines():
        if line.strip():
            return line.strip()
    return ""


def example_blocks(section: DocstringSectionExamples) -> tuple[list[str], list[str]]:
    """Return the fenced code blocks of an examples section and any fence problems."""
    blocks: list[str] = []
    problems: list[str] = []
    for _, content in section.value:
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
