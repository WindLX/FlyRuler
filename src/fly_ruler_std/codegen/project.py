from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

CodegenProjectTarget = Literal["cpp_project", "px4_module"]


@dataclass(frozen=True)
class CodegenProject:
    """Description of an exported source-code project."""

    output_dir: Path
    target: CodegenProjectTarget
    sources: list[Path]
    headers: list[Path]
    metadata_path: Path
    build_hint: str
