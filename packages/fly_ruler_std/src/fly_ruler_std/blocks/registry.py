from __future__ import annotations

from typing import Type, Any, TypeVar
from pydantic import BaseModel, Field

from fly_ruler_core.core import Block, BlockDefinition


# --- 数据交互模型 (DTOs) ---


class BlockMetadata(BaseModel):
    """发送给前端的 Block 元数据，用于构建组件库面板"""

    type_id: str = Field(..., description="Block 的唯一标识符")
    doc: str = Field("", description="Block 的文档/描述")
    category: str = Field("General", description="分类标签，用于前端分组")

    # 关键：Config 的 JSON Schema，前端根据这个生成表单
    config_schema: dict[str, Any] = Field(..., description="JSON Schema for the config")

    # 优化：如果是无配置 Block，直接返回 definition，前端可直接渲染
    is_configless: bool = False
    static_definition: BlockDefinition | None = None


class DefinitionRequest(BaseModel):
    """前端填好配置后，向后端请求定义的请求体"""

    type_id: str
    config_data: dict[str, Any] = {}


# --- 注册表类 ---

BlockType = TypeVar("BlockType", bound=Block)


class BlockRegistry:
    def __init__(self):
        # 存储 type_id -> BlockClass 的映射
        self._blocks: dict[str, Type[Block]] = {}
        # 存储 type_id -> category 的映射（可选）
        self._categories: dict[str, str] = {}

    def register(self, category: str = "General"):
        """
        装饰器：注册一个 Block 类。
        用法:
            @registry.register(category="Math")
            class MyBlock(Block): ...
        """

        def decorator(cls: Type[BlockType]) -> Type[BlockType]:
            # 使用类名作为默认 ID，也可以让用户在类中定义 __block_id__
            type_id = cls.__name__

            if type_id in self._blocks:
                raise ValueError(f"Block with ID '{type_id}' is already registered.")

            self._blocks[type_id] = cls
            self._categories[type_id] = category
            return cls

        return decorator

    def get_block_class(self, type_id: str) -> Type[Block]:
        """根据 ID 获取 Block 类"""
        if type_id not in self._blocks:
            raise KeyError(f"Block type '{type_id}' not found.")
        return self._blocks[type_id]

    def get_categories(self) -> set[str]:
        """获取所有分类标签"""
        return set(self._categories.values())

    def get_catalog(self) -> list[BlockMetadata]:
        """
        API 1: 获取所有注册 Block 的目录。
        前端在加载编辑器时调用此方法。
        """
        categories = set(self._categories.values())
        catalog = []
        for type_id, cls in self._blocks.items():
            # 1. 获取 Config 类
            # 这里的 .Config 是我们在 Block 内部定义的那个类
            ConfigClass = cls.Config

            # 2. 生成 JSON Schema
            # Pydantic 自带的方法，非常方便
            schema = ConfigClass.model_json_schema()

            # 3. 判断是否为无配置 Block
            # 如果 Schema 只有 title 和 type='object' 而没有 properties，或者 properties 为空
            props = schema.get("properties", {})
            is_configless = len(props) == 0

            static_def = None
            if is_configless:
                # 如果是无配置 Block，我们可以直接预计算 Definition
                # 这样前端拖拽出来时，不需要再问后端要端口定义了
                try:
                    # 实例化空的 Config 并调用 define
                    static_def = cls.define(ConfigClass())
                except Exception as e:
                    # 容错：如果静态计算失败，就当作普通 Block 处理
                    print(
                        f"Warning: Failed to pre-calculate definition for {type_id}: {e}"
                    )
                    is_configless = False

            meta = BlockMetadata(
                type_id=type_id,
                doc=cls.__doc__ or "",
                category=self._categories.get(type_id, "General"),
                config_schema=schema,
                is_configless=is_configless,
                static_definition=static_def,
            )
            catalog.append(meta)

        return catalog

    def get_config_schema(self, type_id: str) -> dict[str, Any]:
        """获取某个 Block 的配置 JSON Schema"""
        cls = self.get_block_class(type_id)
        ConfigClass = cls.Config
        return ConfigClass.model_json_schema()

    def resolve_definition(self, request: DefinitionRequest) -> BlockDefinition:
        """
        API 2: 根据配置生成具体的 BlockDefinition。
        前端用户填写完表单后，调用此方法获取端口和状态定义。
        """
        cls = self.get_block_class(request.type_id)
        ConfigClass = cls.Config

        try:
            # 1. 验证并解析配置数据
            config_instance = ConfigClass(**request.config_data)

            # 2. 调用 Block 的静态方法 define
            definition = cls.define(config_instance)
            return definition

        except Exception as e:
            # 这里应该捕获 Pydantic 的 ValidationError 并转换成友好的错误信息
            raise RuntimeError(f"Failed to define block '{request.type_id}': {str(e)}")


# --- 全局单例实例 ---
# 在其他地方使用 from fly_ruler.blocks.registry import global_registry
global_registry = BlockRegistry()

register = global_registry.register
