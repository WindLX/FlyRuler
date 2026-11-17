"""整机配置聚合，不反向参与局部组件方程。"""

from pydantic import BaseModel, ConfigDict, Field

from .components import BodyConfig, PropulsionConfig

__all__ = ["BodyConfig", "AircraftConfig"]


class AircraftConfig(BaseModel):
    """整机拥有标称刚体配置，推进组件只接收自身配置。"""

    model_config = ConfigDict(frozen=True, extra="forbid")
    body: BodyConfig = Field(default_factory=BodyConfig)
    propulsion: PropulsionConfig = Field(default_factory=PropulsionConfig)
