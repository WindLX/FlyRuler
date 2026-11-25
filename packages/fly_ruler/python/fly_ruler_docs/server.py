"""内置多页文档的路由和后台 HTTP 服务生命周期。"""

from __future__ import annotations

import asyncio
import logging
import socket
import sys
import threading
import webbrowser
from contextlib import AbstractContextManager, ExitStack
from importlib.resources import as_file, files
from pathlib import Path
from types import TracebackType

import uvicorn
from starlette.applications import Starlette
from starlette.exceptions import HTTPException
from starlette.responses import Response
from starlette.routing import Mount
from starlette.staticfiles import StaticFiles
from starlette.types import Scope


class _DocumentFiles(StaticFiles):
    """保留目录和静态文件行为，并为无扩展页面查找同名 HTML。"""

    async def get_response(self, path: str, scope: Scope) -> Response:
        """正常路径优先，缺页才尝试 HTML；绝不回退到站点首页。"""
        response: Response | None
        try:
            response = await super().get_response(path, scope)
        except HTTPException as error:
            if error.status_code != 404:
                raise
            response = None
        if (response is None or response.status_code == 404) and not Path(path).suffix:
            return await super().get_response(f"{path}.html", scope)
        if response is None:
            raise HTTPException(status_code=404)
        return response


class DocsServer(AbstractContextManager["DocsServer"]):
    """已就绪的文档服务句柄，由 start 创建，不直接构造。

    通过 close 或退出上下文释放监听、后台线程和静态资源。

    Attributes:
        url: 已就绪服务的实际浏览地址，包含系统分配的端口。
    """

    def __init__(
        self,
        server: uvicorn.Server,
        listener: socket.socket,
        resources: ExitStack,
        host: str,
    ) -> None:
        """保存资源并创建后台线程，启动由 start 统一负责。

        Args:
            server: 内部 Uvicorn 实例。
            listener: 已绑定的监听 socket。
            resources: 关闭时释放的静态资源与 socket。
            host: 浏览地址对应的监听主机。
        """
        self._server = server
        self._listener = listener
        self._resources = resources
        self._ready = threading.Event()
        self._error: BaseException | None = None
        address = "127.0.0.1" if host == "0.0.0.0" else "::1" if host == "::" else host
        port = listener.getsockname()[1]
        self._url = (
            f"http://{'[' + address + ']' if ':' in address else address}:{port}"
        )
        self._thread = threading.Thread(
            target=self._run, name="fly-ruler-docs", daemon=True
        )

    @property
    def url(self) -> str:
        """服务的实际浏览地址，端口由监听 socket 确定。

        Returns:
            包含协议、主机和实际端口的 HTTP 地址。
        """
        return self._url

    def _run(self) -> None:
        """跨线程异常交回调用方，始终唤醒启动等待并释放监听。"""
        try:
            asyncio.run(self._serve())
        except BaseException as error:
            # 线程边界：原始异常由 start/close 显式抛回拥有者，不吞掉错误。
            self._error = error
        finally:
            self._listener.close()
            self._ready.set()

    async def _serve(self) -> None:
        """等待真实就绪，HTTP 服务退出时回收状态监视任务。"""

        async def readiness() -> None:
            """仅在 Uvicorn 完成应用启动后通知调用者。"""
            while not self._server.started:
                await asyncio.sleep(0.01)
            self._ready.set()

        watcher = asyncio.create_task(readiness())
        try:
            await self._server.serve(sockets=[self._listener])
        finally:
            watcher.cancel()
            await asyncio.gather(watcher, return_exceptions=True)

    def close(self) -> None:
        """停止服务并等待线程退出；可重复调用。

        Raises:
            RuntimeError: HTTP 服务线程发生错误，原始异常保留在异常链中。
        """
        self._server.should_exit = True
        try:
            self._thread.join()
        finally:
            self._resources.close()
        if self._error is not None:
            raise RuntimeError("Docs server failed") from self._error

    def __enter__(self) -> DocsServer:
        """返回已经就绪的服务，不重复启动。

        Returns:
            当前文档服务句柄。
        """
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """退出上下文并关闭服务。

        Args:
            exc_type: 上下文抛出的异常类型，没有异常时为 None。
            exc_value: 上下文异常对象，没有异常时为 None。
            traceback: 上下文异常栈，没有异常时为 None。
        """
        self.close()


def start(
    *,
    host: str = "127.0.0.1",
    port: int = 0,
    open_browser: bool = True,
    print_url: bool = True,
) -> DocsServer:
    """后台启动内置文档站点，确认就绪后返回句柄。

    不执行示例，不需要源码仓库或前端构建工具。

    Args:
        host: 监听主机，默认仅本机。对外监听时需自行限制访问范围。
        port: TCP 端口，0 表示系统分配；显式端口冲突直接报错。
        open_browser: 就绪后是否打开默认浏览器；打开失败时日志给出地址。
        print_url: 是否向标准错误输出启动提示和就绪后的实际访问地址。

    Returns:
        提供 url、close 和上下文管理的已就绪服务。

    Raises:
        FileNotFoundError: 发行包未包含内置站点。
        ValueError: 端口不在 0 到 65535 之间。
        OSError: 主机绑定或监听失败，包括显式端口冲突。
        RuntimeError: 后台服务启动或运行失败。
    """
    if not 0 <= port <= 65535:
        raise ValueError("Docs port must be between 0 and 65535")
    with ExitStack() as resources:
        static = resources.enter_context(as_file(files("fly_ruler_docs") / "_static"))
        if not (static / "index.html").is_file():
            raise FileNotFoundError("Docs static site is missing from the package")
        app = Starlette(
            routes=[Mount("/", _DocumentFiles(directory=static, html=True))]
        )
        listener = socket.socket(
            socket.AF_INET6 if ":" in host else socket.AF_INET, socket.SOCK_STREAM
        )
        resources.callback(listener.close)
        if sys.platform == "win32":
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((host, port))
        listener.listen(socket.SOMAXCONN)
        server = DocsServer(
            uvicorn.Server(
                uvicorn.Config(
                    app,
                    loop="asyncio",
                    http="h11",
                    lifespan="on",
                    log_config=None,
                    access_log=False,
                    timeout_graceful_shutdown=5,
                )
            ),
            listener,
            resources.pop_all(),
            host,
        )
        try:
            if print_url:
                print("Starting Docs server...", file=sys.stderr, flush=True)
            server._thread.start()
        except RuntimeError:
            server._resources.close()
            raise
        try:
            server._ready.wait()
        except KeyboardInterrupt:
            server.close()
            raise
        if server._error is not None:
            server.close()
        if not server._server.started:
            server.close()
            raise RuntimeError("Docs server stopped before readiness")
    logger = logging.getLogger(__name__)
    if print_url:
        print(f"Docs URL: {server.url}", file=sys.stderr, flush=True)
    if open_browser:
        try:
            opened = webbrowser.open(server.url)
        except webbrowser.Error as error:
            logger.warning("Cannot open browser: %s; open %s", error, server.url)
        else:
            if not opened:
                logger.warning("Cannot open browser; open %s", server.url)
    return server


def serve(
    *,
    host: str = "127.0.0.1",
    port: int = 0,
    open_browser: bool = True,
    print_url: bool = True,
) -> None:
    """阻塞浏览内置文档，Ctrl+C 关闭服务后返回调用方。

    Args:
        host: 监听主机，默认仅本机。
        port: TCP 端口，0 由系统分配，显式端口冲突直接报错。
        open_browser: 服务就绪后是否打开默认浏览器。
        print_url: 是否向标准错误输出启动提示和就绪后的实际访问地址。

    Raises:
        FileNotFoundError: 发行包未包含内置站点。
        ValueError: 端口不在 0 到 65535 之间。
        OSError: 主机绑定或监听失败，包括显式端口冲突。
        RuntimeError: 后台服务启动或运行失败。
    """
    with start(
        host=host, port=port, open_browser=open_browser, print_url=print_url
    ) as server:
        try:
            while server._thread.is_alive():
                server._thread.join(timeout=0.2)
        except KeyboardInterrupt:
            pass
