"""fr-graph 的 Python 命令行入口。"""

import signal
from pathlib import Path
from types import FrameType
from typing import Annotated

import typer

from .server import serve

app = typer.Typer(invoke_without_command=True, no_args_is_help=False)


def _stop(signum: int, frame: FrameType | None) -> None:
    """把进程终止信号转换成 KeyboardInterrupt，交给服务上下文执行统一关闭。"""
    raise KeyboardInterrupt


def run(
    artifact: Path, host: str, port: int, open_browser: bool, print_url: bool = True
) -> None:
    """显示启动信息并把可恢复的输入错误转为非零退出码。"""

    previous = signal.signal(signal.SIGTERM, _stop)
    try:
        serve(
            artifact,
            host=host,
            port=port,
            open_browser=open_browser,
            print_url=print_url,
        )
    except KeyboardInterrupt:
        return
    except (OSError, ValueError, RuntimeError) as error:
        typer.echo(f"Graph: {error}", err=True)
        raise typer.Exit(1) from error
    finally:
        signal.signal(signal.SIGTERM, previous)


@app.callback()
def main(
    ctx: typer.Context,
    artifact: Path = Path("build/flyruler"),
    host: str = "127.0.0.1",
    port: Annotated[int, typer.Option(min=0, max=65535)] = 18001,
    open_browser: bool = True,
    print_url: Annotated[
        bool,
        typer.Option(
            "--print-url/--no-print-url", help="打印启动提示和就绪后的访问地址。"
        ),
    ] = True,
) -> None:
    """在浏览器查看 FlyRuler 模型拓扑。"""
    if ctx.invoked_subcommand is None:
        run(artifact, host, port, open_browser, print_url)


@app.command("serve")
def serve_command(
    artifact: Path = Path("build/flyruler"),
    host: str = "127.0.0.1",
    port: Annotated[int, typer.Option(min=0, max=65535)] = 18001,
    open_browser: bool = True,
    print_url: Annotated[
        bool,
        typer.Option(
            "--print-url/--no-print-url", help="打印启动提示和就绪后的访问地址。"
        ),
    ] = True,
) -> None:
    """启动模型拓扑网页。"""
    run(artifact, host, port, open_browser, print_url)
