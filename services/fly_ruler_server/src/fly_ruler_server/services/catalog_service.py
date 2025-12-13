from fly_ruler.blocks.registry import (
    global_registry,
    DefinitionRequest,
    BlockDefinition,
    BlockMetadata,
)


class CatalogService:
    def get_all_blocks(self) -> list[BlockMetadata]:
        return global_registry.get_catalog()

    def resolve_definition(self, req: DefinitionRequest) -> BlockDefinition:
        return global_registry.resolve_definition(req)


# 单例模式（如果不需要状态，简单的模块级函数也可以，但类方便扩展）
catalog_service = CatalogService()
