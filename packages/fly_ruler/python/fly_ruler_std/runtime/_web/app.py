"""包内静态资源、健康检查与未知API的统一托管。"""

from importlib.resources import files
from pathlib import Path

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import BaseRoute, Mount, Route
from starlette.staticfiles import StaticFiles


def create_app(package: str, routes: list[BaseRoute]) -> Starlette:
    """挂载领域路由与已构建静态资源；不把缺失JS/CSS回退为HTML。"""
    static = Path(str(files(package).joinpath("_static")))
    if not (static / "index.html").is_file():
        raise FileNotFoundError(
            f"Web assets missing for {package}; "
            "run just build in the frontend directory"
        )

    async def health(request: Request) -> Response:
        return JSONResponse({"status": "ok"})

    async def missing(request: Request) -> Response:
        return JSONResponse({"detail": "Not found"}, status_code=404)

    async def homepage(request: Request) -> Response:
        return FileResponse(static / "index.html")

    return Starlette(
        routes=[
            Route("/api/health", health),
            *routes,
            Route("/api/{path:path}", missing),
            Route("/", homepage),
            Mount("/", app=StaticFiles(directory=static)),
        ]
    )
