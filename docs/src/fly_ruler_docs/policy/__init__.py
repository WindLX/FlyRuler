"""注释与正文规范（policy seam）的纯文本规则。"""

from __future__ import annotations

from .check_docstrings import run
from .style_rules import GOOGLE_SECTIONS, style_issues

__all__ = ["GOOGLE_SECTIONS", "run", "style_issues"]
