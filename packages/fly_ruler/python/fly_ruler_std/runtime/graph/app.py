"""Graph 的只读拓扑路由。"""

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import Route

from .._web.app import create_app as create_web_app


def create_app(content: bytes) -> Starlette:
    """将固定拓扑快照交给共用网页托管层。"""

    async def system(request: Request) -> Response:
        return Response(content, media_type="application/json")

    return create_web_app(__package__, [Route("/api/system", system)])
