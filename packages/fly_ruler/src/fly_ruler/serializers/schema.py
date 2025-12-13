from typing import Any
from pydantic import BaseModel, Field

from fly_ruler.core.system import Connection

ConnectionData = Connection


class BlockInstanceData(BaseModel):
    """单个 Block 的序列化数据"""

    name: str
    type_id: str
    config: dict[str, Any] = {}
    # 用于存储前端 UI 信息 (x, y, color, etc.)，后端不处理但负责透传
    ui_data: dict[str, Any] = Field(default_factory=dict)


class SystemData(BaseModel):
    """整个系统的序列化格式 (File Format)"""

    name: str
    blocks: list[BlockInstanceData]
    connections: list[ConnectionData]

    # 元数据，比如版本号
    version: str = "1.0"
