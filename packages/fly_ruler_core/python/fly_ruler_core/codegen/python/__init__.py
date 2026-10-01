"""Python backend module generation.

The public compiler selects one of the three backend dialects. Internal users
should construct :class:`PythonModuleGenerator` rather than subclassing it;
operation syntax belongs in the adjacent lowering modules.
"""

from .generator import PythonBackend, PythonModuleGenerator

__all__ = ["PythonBackend", "PythonModuleGenerator"]
