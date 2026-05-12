"""
FlyRuler native code generation.

Convert a CasADi-based CompiledModel into a C++ native module
with optional OpenMP batch execution.
"""

from __future__ import annotations

from .api import codegen
from .config import CodegenConfig
from .model import NativeCompiledModel

__all__ = [
    "CodegenConfig",
    "NativeCompiledModel",
    "codegen",
]
