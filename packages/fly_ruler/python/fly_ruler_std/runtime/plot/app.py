"""Plot固定数据快照路由；浏览器只查询已登记曲线。"""

import json
from math import isfinite

import numpy as np
from pydantic import ValidationError
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse, PlainTextResponse, Response
from starlette.routing import Route

from fly_ruler_std.runtime._web.app import _create_app as create_web_app

from .data import _display, _nearest
from .model import Presentation, View


def _create_app(view: View) -> Starlette:
    """冻结视图描述与曲线映射，不接受文件路径或执行代码请求。"""
    presentation, curves = view.snapshot()

    descriptions: dict[str, dict[str, int | float | None]] = {}
    for key, curve in curves.items():
        finite = curve.x[np.isfinite(curve.x)]
        positive = curve.x[np.isfinite(curve.x) & np.isfinite(curve.y) & (curve.x > 0)]
        descriptions[key] = {
            "points": len(curve.x),
            "xmin": float(finite.min()) if finite.size else None,
            "xmax": float(finite.max()) if finite.size else None,
            "positive_xmin": float(positive.min()) if positive.size else None,
            "positive_xmax": float(positive.max()) if positive.size else None,
        }

    async def description(request: Request) -> Response:
        """交付布局、曲线元数据与二进制编码描述，不重复传输全部样本。"""
        return JSONResponse(
            {
                "presentation": presentation.model_dump(),
                "curves": descriptions,
                "encoding": "float64-le-xy",
                "version": 1,
            }
        )

    async def series(request: Request) -> Response:
        """按曲线 ID 与视口请求返回采样序列；未知曲线或非法查询明确响应错误。"""
        try:
            key = request.query_params["id"]
            if key not in curves:
                return JSONResponse({"detail": "Unknown curve"}, status_code=404)
            width = int(request.query_params.get("width", "1000"))
            if not 1 <= width <= 8192:
                raise ValueError("width must be between 1 and 8192")
            low = request.query_params.get("xmin")
            high = request.query_params.get("xmax")
            xmin, xmax = (
                (None if low is None else float(low)),
                (None if high is None else float(high)),
            )
            if any(v is not None and not isfinite(v) for v in (xmin, xmax)):
                raise ValueError("Range must be finite")
            if xmin is not None and xmax is not None and xmin >= xmax:
                raise ValueError("Range must increase")
            if request.query_params.get("exact") == "1":
                x = float(request.query_params["x"])
                y_raw = request.query_params.get("y")
                y = None if y_raw is None else float(y_raw)
                if not isfinite(x) or (y is not None and not isfinite(y)):
                    raise ValueError("Coordinates must be finite")
                return JSONResponse(
                    await run_in_threadpool(_nearest, curves[key], x, y)
                )
            content = await run_in_threadpool(_display, curves[key], width, xmin, xmax)
            return Response(
                content,
                media_type="application/octet-stream",
                headers={"Cache-Control": "no-store"},
            )
        except (ValueError, KeyError) as error:
            return JSONResponse({"detail": str(error)}, status_code=400)

    async def export(request: Request) -> Response:
        """校验用户提交的展示配置及曲线引用，再导出独立网页，不修改服务原配置。"""
        try:
            value = Presentation.model_validate(await request.json())
            refs = set(value.curves) | {
                key for panel in value.panels for key in panel.curves
            }
            if refs - curves.keys():
                raise ValueError(f"Missing curves: {sorted(refs - curves.keys())}")
            return PlainTextResponse(
                value.python(),
                headers={"Content-Disposition": 'attachment; filename="appearance.py"'},
            )
        except (ValidationError, ValueError, json.JSONDecodeError) as error:
            return JSONResponse({"detail": str(error)}, status_code=400)

    return create_web_app(
        __package__,
        [
            Route("/api/view", description),
            Route("/api/series", series),
            Route("/api/presentation/python", export, methods=["POST"]),
        ],
    )
