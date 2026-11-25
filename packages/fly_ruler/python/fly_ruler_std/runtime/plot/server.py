"""Python View的阻塞与后台网页入口。"""

from fly_ruler_std.runtime._web.server import _start_app, _WebServer

from .app import _create_app
from .model import View


class _PlotServer(_WebServer):
    """提供 Plot 的启动提示与错误标签。"""

    name = "Plot"


def start(
    view: View,
    *,
    host: str = "127.0.0.1",
    port: int = 0,
    open_browser: bool = True,
    print_url: bool = True,
) -> _WebServer:
    """后台启动固定快照，服务就绪后返回url/close/上下文句柄。

    Args:
        view: 已登记曲线的View，启动时冻结快照。
        host: 监听地址，默认仅本机。
        port: 监听端口，0由系统分配，固定端口冲突直接报错。
        open_browser: 就绪后是否打开浏览器。
        print_url: 是否向标准错误输出启动提示和就绪后的实际访问地址。

    Returns:
        具有url、close与上下文管理能力的就绪服务句柄。
    """
    return _start_app(
        _create_app(view),
        host=host,
        port=port,
        open_browser=open_browser,
        print_url=print_url,
        server_type=_PlotServer,
    )


def serve(
    view: View,
    *,
    host: str = "127.0.0.1",
    port: int = 18000,
    open_browser: bool = True,
    print_url: bool = True,
) -> None:
    """阻塞查看，Ctrl+C释放服务并返回，不退出调用进程。

    Args:
        view: 已登记曲线的View，启动时冻结快照。
        host: 监听地址，默认仅本机。
        port: 监听端口，0由系统分配，固定端口冲突直接报错。
        open_browser: 就绪后是否打开浏览器。
        print_url: 是否向标准错误输出启动提示和就绪后的实际访问地址。
    """
    with start(
        view, host=host, port=port, open_browser=open_browser, print_url=print_url
    ) as server:
        server.wait()
