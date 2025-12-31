from fly_ruler.blocks.registry import (
    global_registry,
    DefinitionRequest,
    BlockDefinition,
    BlockMetadata,
)


class CatalogService:
    def get_categories(self) -> set[str]:
        return global_registry.get_categories()

    def get_all_blocks(self) -> list[BlockMetadata]:
        return global_registry.get_catalog()

    def resolve_definition(self, req: DefinitionRequest) -> BlockDefinition:
        return global_registry.resolve_definition(req)


catalog_service = CatalogService()
