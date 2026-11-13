"""轻量生成契约；导入本模块不装载 lowering 或数值后端。"""

from ._types import ResourceMap
from .errors import BackendCapabilityError

__all__ = ["BackendCapabilityError", "ResourceMap"]
