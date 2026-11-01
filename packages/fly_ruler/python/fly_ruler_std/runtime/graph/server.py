"""嵌入 Python 进程的 Graph 服务生命周期。"""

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

import uvicorn

from .app import create_app
from .source import GraphSource, snapshot


class GraphServer(AbstractContextManager["GraphServer"]):
    """已启动的 Graph 服务；由 close 或上下文退出释放监听与后台线程。

    通过 start 创建，不直接构造。服务在当前 Python 进程退出时结束。

    Args:
        server: start 创建的内部 HTTP 服务器，不由调用者手工提供。
        listener: start 已绑定的内部监听 socket。
        host: 用于生成访问地址的监听主机。

    Attributes:
        url: 已就绪服务的实际访问地址。
    """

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
            target=self._run, name="fly-ruler-graph", daemon=True
        )

    def _run(self) -> None:
        try:
            asyncio.run(self._serve())
        except BaseException as error:
            # 线程异常交回启动方/关闭方，不能只打印在线程里。
            self._error = error
        finally:
            self._ready.set()
            self._listener.close()

    async def _serve(self) -> None:
        async def readiness() -> None:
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
        """停止接收连接并等待服务线程退出；可重复调用。

        Raises:
            RuntimeError: 服务线程发生运行错误。
        """
        self._server.should_exit = True
        self._thread.join()
        if self._error is not None:
            raise RuntimeError("Graph server failed") from self._error

    def __enter__(self) -> GraphServer:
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


def start(
    source: GraphSource,
    *,
    host: str = "127.0.0.1",
    port: int = 0,
    open_browser: bool = True,
) -> GraphServer:
    """后台启动 Graph，绑定失败或快照错误直接抛出，就绪后才返回。

    Args:
        source: 编译模型、产物目录、清单或构建搜索目录。
        host: 监听地址，默认仅本机。
        port: 监听端口；0 由系统分配，不对固定端口静默重试。
        open_browser: 就绪后打开浏览器；失败时警告并保留服务。

    Returns:
        具有 url、close 和上下文管理能力的已启动服务。

    Raises:
        OSError: 地址绑定或文件读取失败。
        ValueError: 产物格式或拓扑完整性错误。
        RuntimeError: HTTP 服务启动失败。
    """
    if not 0 <= port <= 65535:
        raise ValueError("Graph port must be between 0 and 65535")
    app = create_app(snapshot(source))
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
        server = GraphServer(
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
        raise RuntimeError("Graph server stopped before readiness")
    logging.getLogger(__name__).info("Graph URL: %s", server.url)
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


def serve(
    source: GraphSource,
    *,
    host: str = "127.0.0.1",
    port: int = 18001,
    open_browser: bool = True,
) -> None:
    """阻塞查看模型，Ctrl+C 关闭服务并返回，不退出调用进程。

    Args:
        source: 编译模型或产物/搜索目录路径。
        host: 监听地址。
        port: 监听端口，默认 18001。
        open_browser: 是否自动打开浏览器。

    Raises:
        OSError: 地址绑定或文件读取失败。
        ValueError: 产物解析或完整性校验失败。
        RuntimeError: HTTP 服务运行失败。
    """
    with start(source, host=host, port=port, open_browser=open_browser) as server:
        try:
            while server._thread.is_alive():
                # 不在可被 Ctrl+C 中断的等待中 join；由 close 统一等待线程结束。
                sleep(0.2)
        except KeyboardInterrupt:
            pass
