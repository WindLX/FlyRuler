"""Graph 模型快照与共用网页服务器的公开入口。"""

from fly_ruler_std.runtime._web.server import _start_app, _WebServer

from .app import _create_app
from .source import GraphSource, _snapshot


class GraphServer(_WebServer):
    """已启动的Graph服务，公开url、close与上下文管理。"""

    name = "Graph"
    """服务日志与错误信息中的领域名称。"""


def start(
    source: GraphSource,
    *,
    host: str = "127.0.0.1",
    port: int = 0,
    open_browser: bool = True,
    print_url: bool = True,
) -> GraphServer:
    """后台启动只读拓扑服务，就绪后返回；错误直接交给调用者。

    Args:
        source: 编译模型或磁盘产物路径。
        host: 监听地址，默认仅本机。
        port: 监听端口，0由系统分配，固定端口冲突直接报错。
        open_browser: 就绪后是否打开浏览器。
        print_url: 是否向标准错误输出启动提示和就绪后的实际访问地址。

    Returns:
        具有url、close与上下文管理能力的就绪服务句柄。
    """
    return _start_app(
        _create_app(_snapshot(source)),
        host=host,
        port=port,
        open_browser=open_browser,
        print_url=print_url,
        server_type=GraphServer,
    )


def serve(
    source: GraphSource,
    *,
    host: str = "127.0.0.1",
    port: int = 18001,
    open_browser: bool = True,
    print_url: bool = True,
) -> None:
    """阻塞查看模型；Ctrl+C关闭服务，不退出调用进程。

    Args:
        source: 编译模型或磁盘产物路径。
        host: 监听地址，默认仅本机。
        port: 监听端口，0由系统分配，固定端口冲突直接报错。
        open_browser: 就绪后是否打开浏览器。
        print_url: 是否向标准错误输出启动提示和就绪后的实际访问地址。
    """
    with start(
        source, host=host, port=port, open_browser=open_browser, print_url=print_url
    ) as server:
        server.wait()
