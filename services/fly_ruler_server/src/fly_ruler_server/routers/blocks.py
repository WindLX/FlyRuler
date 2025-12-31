from fastapi import APIRouter, HTTPException
from fly_ruler.blocks.registry import (
    DefinitionRequest,
    BlockDefinition,
    BlockMetadata,
)

from fly_ruler_server.services.catalog_service import catalog_service
from fly_ruler_server.schemas.common import ResponseBase

router = APIRouter()


@router.get("/categories", response_model=ResponseBase[set[str]])
async def get_categories():
    data = catalog_service.get_categories()
    return ResponseBase(data=data)


@router.get("/catalog", response_model=ResponseBase[list[BlockMetadata]])
async def get_catalog():
    data = catalog_service.get_all_blocks()
    return ResponseBase(data=data)


@router.post("/definition", response_model=ResponseBase[BlockDefinition])
async def get_definition(req: DefinitionRequest):
    try:
        definition = catalog_service.resolve_definition(req)
        return ResponseBase(data=definition)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
