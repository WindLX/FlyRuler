from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# 引入核心库组件
# 哪怕 fly-ruler 还在开发中，因为配置了 workspace，这里可以直接 import
from fly_ruler.core import BlockDefinition
from fly_ruler.backends import CasADiBackend
from fly_ruler.blocks import global_registry, DefinitionRequest, BlockMetadata
from fly_ruler.serializers.schema import SystemData
from fly_ruler.serializers.system_serializer import SystemSerializer

# --- 初始化 ---

app = FastAPI(title="FlyRuler Backend")

# 配置 CORS，允许前端（假设运行在 localhost:3000）访问
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 开发阶段允许所有，生产环境请限制
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 实例化序列化器 (默认使用 Casadi 后端进行校验)
# 注意：这里我们只是为了校验和反序列化，并不一定立即运行计算
serializer = SystemSerializer(backend_cls=CasADiBackend)


# --- 请求/响应模型 ---


class SaveProjectRequest(BaseModel):
    """保存/校验请求：包含系统数据和 UI 布局数据"""

    system: SystemData
    ui: dict[str, Any] = {}  # x, y 坐标等


class ValidationResponse(BaseModel):
    valid: bool
    message: str


# --- 接口实现 ---


@app.get("/")
async def root():
    return {"message": "FlyRuler Modeling Server is Running"}


@app.get("/api/blocks/catalog", response_model=list[BlockMetadata])
async def get_catalog():
    """
    前端初始化时调用，获取所有可用 Block 列表及其 Config Schema。
    """
    return global_registry.get_catalog()


@app.post("/api/blocks/definition", response_model=BlockDefinition)
async def get_block_definition(request: DefinitionRequest):
    """
    当用户在前端填写完 Config 表单后调用，返回具体的端口定义。
    """
    try:
        definition = global_registry.resolve_definition(request)
        return definition
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/system/validate", response_model=ValidationResponse)
async def validate_system(data: SystemData):
    """
    校验系统连通性。
    前端可以将当前的 JSON 发送过来，后端尝试反序列化。
    如果反序列化成功（即 load() 没有报错），说明逻辑结构是合法的。
    """
    try:
        # 尝试加载系统
        # 这会触发 add_block, connect, expose_input 等一系列逻辑
        # 如果有循环引用、端口不匹配、类型错误，这里会抛出异常
        _ = serializer.load(data)

        return ValidationResponse(valid=True, message="System is valid.")

    except Exception as e:
        # 捕获 DefinitionError, PortError 等
        return ValidationResponse(valid=False, message=f"Validation Error: {str(e)}")


@app.post("/api/system/simulate")
async def simulate_system(data: SystemData):
    """
    (示例) 运行仿真。
    将 JSON -> System -> 编译 Casadi 函数 -> 运行一步 -> 返回结果
    """
    try:
        system = serializer.load(data)

        # 这里需要你在 System 类中实现 compile 方法
        # func = system.compile()
        # res = func(...)

        return {
            "status": "success",
            "message": "Simulation not implemented yet but System loaded successfully.",
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
