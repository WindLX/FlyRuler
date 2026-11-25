"""嵌入 Python 进程的 Web 服务生命周期。"""

from __future__ import annotations

import asyncio
import logging
import socket
import sys
import threading
import webbrowser
from contextlib import AbstractContextManager
from time import sleep
from types import TracebackType
from typing import TypeVar

import uvicorn
from starlette.applications import Starlette

ServerT = TypeVar("ServerT", bound="_WebServer")


class _WebServer(AbstractContextManager["_WebServer"]):
    """已启动的 Web 服务；由 close 或上下文退出释放监听与后台线程。

    通过 start 创建，不直接构造。服务在当前 Python 进程退出时结束。

    Args:
        server: start 创建的内部 HTTP 服务器，不由调用者手工提供。
        listener: start 已绑定的内部监听 socket。
        host: 用于生成访问地址的监听主机。

    Attributes:
        url: 已就绪服务的实际访问地址。
    """

    name: str = "Web"

    def __init__(
        self, server: uvicorn.Server, listener: socket.socket, host: str
    ) -> None:
        """保存已绑定的监听资源并准备后台服务线程，由 start 调用。

        Args:
            server: 内部 Uvicorn 实例。
            listener: 已绑定的监听 socket。
            host: 访问地址使用的主机名。
        """
        self._server = server
        self._listener = listener
        self._error: BaseException | None = None
        self._ready = threading.Event()
        port = listener.getsockname()[1]
        address = "127.0.0.1" if host == "0.0.0.0" else "::1" if host == "::" else host
        self.url: str = (
            f"http://{'[' + address + ']' if ':' in address else address}:{port}"
        )
        self._thread = threading.Thread(
            target=self._run, name=f"fly-ruler-{self.name.lower()}", daemon=True
        )

    def _run(self) -> None:
        """在后台线程运行事件循环；保存异常供拥有者查询，并始终释放监听与就绪等待。"""
        try:
            asyncio.run(self._serve())
        except BaseException as error:
            # 线程异常交回启动方/关闭方，不能只打印在线程里。
            self._error = error
        finally:
            self._ready.set()
            self._listener.close()

    async def _serve(self) -> None:
        """运行 HTTP 服务并监视启动状态，退出时取消并等待就绪监视任务。"""

        async def readiness() -> None:
            """等待 Uvicorn 真正进入启动状态后通知拥有者，避免提前返回服务句柄。"""
            while not self._server.started:
                await asyncio.sleep(0.01)
            self._ready.set()

        watcher = asyncio.create_task(readiness())
        try:
            await self._server.serve(sockets=[self._listener])
        finally:
            watcher.cancel()
            await asyncio.gather(watcher, return_exceptions=True)

    def wait(self) -> None:
        """阻塞等待；Ctrl+C 后由上下文统一关闭。"""
        try:
            while self._thread.is_alive():
                sleep(0.2)
        except KeyboardInterrupt:
            pass

    def close(self) -> None:
        """停止接收连接并等待服务线程退出；可重复调用。

        Raises:
            RuntimeError: 服务线程发生运行错误。
        """
        self._server.should_exit = True
        self._thread.join()
        if self._error is not None:
            raise RuntimeError(f"{self.name} server failed") from self._error

    def __enter__(self) -> _WebServer:
        """返回已启动服务，不重复启动线程。"""
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """退出上下文时等待服务关闭。"""
        self.close()


def _start_app(
    app: Starlette,
    *,
    host: str,
    port: int,
    open_browser: bool,
    print_url: bool,
    server_type: type[ServerT],
) -> ServerT:
    """绑定指定应用，就绪后返回；固定端口冲突直接抛错。"""
    if not 0 <= port <= 65535:
        raise ValueError("Web port must be between 0 and 65535")
    listener = socket.socket(
        socket.AF_INET6 if ":" in host else socket.AF_INET, socket.SOCK_STREAM
    )
    try:
        if sys.platform == "win32":
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((host, port))
        listener.listen(socket.SOMAXCONN)
        server = server_type(
            uvicorn.Server(
                uvicorn.Config(
                    app,
                    loop="asyncio",
                    http="h11",
                    lifespan="on",
                    log_config=None,
                    access_log=False,
                )
            ),
            listener,
            host,
        )
        if print_url:
            print(f"Starting {server.name} server...", file=sys.stderr, flush=True)
        server._thread.start()
    except (OSError, RuntimeError):
        listener.close()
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
        raise RuntimeError("Web server stopped before readiness")
    if print_url:
        print(f"{server.name} URL: {server.url}", file=sys.stderr, flush=True)
    if open_browser:
        try:
            opened = webbrowser.open(server.url)
        except webbrowser.Error as error:
            logging.getLogger(__name__).warning(
                "Cannot open browser: %s; open %s", error, server.url
            )
        else:
            if not opened:
                logging.getLogger(__name__).warning(
                    "Cannot open browser; open %s", server.url
                )
    return server
