from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from fly_ruler_server.config import settings
from fly_ruler_server.routers import blocks, system


# --- 关键：预加载 Blocks ---
def load_plugins():
    """
    在这里导入所有需要注册到系统的 Block 库。
    """
    import fly_ruler.blocks.std  # 假设你的标准库在这里
    import fly_ruler.blocks.io

    # import my_custom_blocks ...
    print("Plugins loaded and Blocks registered.")


# --- Lifespan (启动/关闭事件) ---
@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动时执行
    load_plugins()
    yield
    # 关闭时执行 (如有清理逻辑)


# --- App 初始化 ---
app = FastAPI(
    title=settings.PROJECT_NAME,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    lifespan=lifespan,
)

# --- CORS ---
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- 注册路由 ---
app.include_router(
    blocks.router, prefix=f"{settings.API_V1_STR}/blocks", tags=["blocks"]
)
app.include_router(
    system.router, prefix=f"{settings.API_V1_STR}/system", tags=["system"]
)


@app.get("/")
async def root():
    return {"message": "FlyRuler Server is running"}
