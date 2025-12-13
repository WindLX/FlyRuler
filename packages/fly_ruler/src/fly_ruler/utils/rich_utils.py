from rich.console import Console

_global_console: Console | None = None


def get_console() -> Console:
    """获取全局 Rich 控制台实例"""
    global _global_console
    if _global_console is None:
        _global_console = Console()
    return _global_console
