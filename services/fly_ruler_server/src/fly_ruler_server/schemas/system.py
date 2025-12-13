from typing import Any
from pydantic import BaseModel
from fly_ruler.serializers.schema import SystemData


class ValidationRequest(BaseModel):
    system: SystemData
    # 以后可以扩展，比如 strict_mode: bool = True


class SimulationRequest(BaseModel):
    system: SystemData
    t_span: tuple[float, float] = (0.0, 10.0)
    # ... 其他仿真参数
