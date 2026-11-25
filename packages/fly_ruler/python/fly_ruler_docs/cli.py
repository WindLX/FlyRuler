"""fr-docs 的静态文档阅读命令，不包含仓库维护工具。"""

import signal
from importlib.metadata import version
from types import FrameType
from typing import Annotated

import typer

from .server import serve

_app = typer.Typer(invoke_without_command=True, no_args_is_help=False)


def _version(show: bool) -> None:
    """按需显示统一发行版本，不启动服务或访问静态资源。"""
    if show:
        typer.echo(f"fr-docs {version('fly-ruler')}")
        raise typer.Exit()


def _stop(signum: int, frame: FrameType | None) -> None:
    """把进程终止请求交给服务上下文清理。"""
    raise KeyboardInterrupt


def _run(host: str, port: int, no_open: bool, print_url: bool = True) -> None:
    """处理服务退出信号及用户可修正的启动错误。"""
    previous = signal.signal(signal.SIGTERM, _stop)
    try:
        serve(host=host, port=port, open_browser=not no_open, print_url=print_url)
    except KeyboardInterrupt:
        return
    except (OSError, ValueError, RuntimeError) as error:
        typer.echo(f"Docs: {error}", err=True)
        raise typer.Exit(1) from error
    finally:
        signal.signal(signal.SIGTERM, previous)


@_app.callback()
def _default(
    ctx: typer.Context,
    host: str = "127.0.0.1",
    port: Annotated[int, typer.Option(min=0, max=65535)] = 0,
    no_open: Annotated[bool, typer.Option("--no-open")] = False,
    print_url: Annotated[
        bool,
        typer.Option(
            "--print-url/--no-print-url", help="打印启动提示和就绪后的访问地址。"
        ),
    ] = True,
    show_version: Annotated[
        bool, typer.Option("--version", callback=_version, is_eager=True)
    ] = False,
) -> None:
    """在浏览器打开随 FlyRuler 安装的文档。"""
    if ctx.invoked_subcommand is None:
        _run(host, port, no_open, print_url)


@_app.command("serve")
def _serve_command(
    host: str = "127.0.0.1",
    port: Annotated[int, typer.Option(min=0, max=65535)] = 0,
    no_open: Annotated[bool, typer.Option("--no-open")] = False,
    print_url: Annotated[
        bool,
        typer.Option(
            "--print-url/--no-print-url", help="打印启动提示和就绪后的访问地址。"
        ),
    ] = True,
) -> None:
    """启动内置文档站点，Ctrl+C 关闭。"""
    _run(host, port, no_open, print_url)


def _main() -> None:
    """运行 fr-docs 命令。"""
    _app()


if __name__ == "__main__":
    _main()
