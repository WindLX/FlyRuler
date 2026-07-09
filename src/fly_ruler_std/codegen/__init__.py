"""
FlyRuler native code generation.

Convert a CasADi-based CompiledModel into a C++ native module
with optional OpenMP batch execution.
"""

from __future__ import annotations

from .api import codegen, export_codegen_project
from .config import CodegenConfig
from .model import NativeCompiledModel
from .project import CodegenProject

__all__ = [
    "CodegenConfig",
    "CodegenProject",
    "NativeCompiledModel",
    "codegen",
    "export_codegen_project",
]
