"""只读 HTTP 路由与包内静态网页。"""

from importlib.resources import files
from pathlib import Path

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles


def create_app(content: bytes) -> Starlette:
    """创建固定拓扑快照的网页应用；缺少构建资源时立即报错。"""
    static = Path(str(files(__package__).joinpath("_static")))
    if not (static / "index.html").is_file():
        raise FileNotFoundError(
            "Graph web assets missing; run just build in packages/fly_ruler/graph"
        )

    async def health(request: Request) -> Response:
        return JSONResponse({"status": "ok"})

    async def system(request: Request) -> Response:
        return Response(content, media_type="application/json")

    async def api_not_found(request: Request) -> Response:
        return JSONResponse({"detail": "Not found"}, status_code=404)

    async def homepage(request: Request) -> Response:
        return FileResponse(static / "index.html")

    # Graph 不使用客户端路径路由；只给根路径首页，不把缺失 JS/CSS 当作 HTML。
    return Starlette(
        routes=[
            Route("/api/health", health),
            Route("/api/system", system),
            Route("/api/{path:path}", api_not_found),
            Route("/", homepage),
            Mount("/", app=StaticFiles(directory=static)),
        ]
    )
