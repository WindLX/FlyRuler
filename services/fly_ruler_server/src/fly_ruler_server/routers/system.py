from fastapi import APIRouter, HTTPException

from fly_ruler_server.schemas.system import ValidationRequest, SimulationRequest
from fly_ruler_server.schemas.common import ResponseBase
from fly_ruler_server.services.system_service import system_service

router = APIRouter()


@router.post("/validate", response_model=ResponseBase[bool])
async def validate_system(req: ValidationRequest):
    try:
        system_service.validate_system(req.system)
        return ResponseBase(data=True, message="System is valid")
    except Exception as e:
        # 这里可以做更细致的错误分类，比如返回具体是哪个 Block 错了
        return ResponseBase(
            success=False, message=f"Validation Failed: {str(e)}", data=False
        )


@router.post("/simulate", response_model=ResponseBase[dict])
async def simulate_system(req: SimulationRequest):
    # TODO: 实现仿真
    return ResponseBase(data={"status": "not_implemented"})
