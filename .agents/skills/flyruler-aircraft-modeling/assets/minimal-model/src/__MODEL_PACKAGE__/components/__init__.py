"""模型专有物理组件的公开入口。"""

from .body import BodyConfig, MassProperties
from .propulsion import Propulsion, PropulsionConfig

__all__ = ["BodyConfig", "MassProperties", "Propulsion", "PropulsionConfig"]
