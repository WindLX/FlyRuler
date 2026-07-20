"""Metadata returned for exported C++ and PX4 source projects."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from ..artifacts import Artifact

CodegenProjectTarget = Literal["cpp_project", "px4_module"]


@dataclass(frozen=True)
class CodegenProject:
    """Description of an exported source-code project."""

    output_dir: Path
    target: CodegenProjectTarget
    artifact: Artifact | None
    build_hint: str
