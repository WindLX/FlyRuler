"""包内静态资源、健康检查与未知API的统一托管。"""

from importlib.resources import files
from pathlib import Path

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import BaseRoute, Mount, Route
from starlette.staticfiles import StaticFiles


async def _missing(request: Request) -> Response:
    """以 JSON 404 响应未知接口，而不返回单页应用入口。"""
    return JSONResponse({"detail": "Not found"}, status_code=404)


async def _health(request: Request) -> Response:
    """返回服务存活状态，不触发模型读取或数值执行。"""
    return JSONResponse({"status": "ok"})


def _create_app(package: str, routes: list[BaseRoute]) -> Starlette:
    """挂载领域路由与已构建静态资源；不把缺失JS/CSS回退为HTML。"""
    static = Path(str(files(package).joinpath("_static")))
    if not (static / "index.html").is_file():
        raise FileNotFoundError(
            f"Web assets missing for {package}; "
            "run just build in the frontend directory"
        )

    async def homepage(request: Request) -> Response:
        """返回当前应用静态目录中的入口页面。"""
        return FileResponse(static / "index.html")

    return Starlette(
        routes=[
            Route("/api/health", _health),
            *routes,
            Route("/api/{path:path}", _missing),
            Route("/", homepage),
            Mount("/", app=StaticFiles(directory=static)),
        ]
    )
