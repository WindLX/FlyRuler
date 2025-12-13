import cmd
import numpy as np

from rich.console import Console
from rich.table import Table

from .core import DebuggerSession


class FrdbUI(cmd.Cmd):
    intro = "Welcome to frdb (FlyRuler Debugger). Type help or ? to list commands.\n"
    prompt = "(frdb) "

    def __init__(self, session: DebuggerSession):
        super().__init__()
        self.session = session
        self.console = Console()

    def do_p(self, arg: str):
        """Print variable value. Usage: p aircraft.pos_ned"""
        val = self.session.get_value(arg)
        if val is not None:
            self.console.print(f"[bold green]{arg}[/bold green] = {val}")
        else:
            self.console.print(f"[red]Variable '{arg}' not found.[/red]")

    def do_list(self, arg: str):
        """List all variables matching a pattern. Usage: list aircraft.*"""
        # ... 实现搜索 Layout 的逻辑 ...
        pass

    def do_set(self, arg: str):
        """Set variable value. Usage: set aircraft.mass 1500"""
        try:
            key, val_str = arg.split(" ")
            val = float(val_str)
            self.session.set_value(key, val)
            self.console.print(f"Set [bold]{key}[/bold] to {val}")
        except Exception as e:
            self.console.print(f"[red]Error setting value: {e}[/red]")

    def do_c(self, arg: str) -> bool:
        """Continue simulation"""
        return True  # 返回 True 会停止 cmd 循环，恢复仿真

    def do_s(self, arg: str) -> bool:
        """Step forward one frame"""
        self.session.step_mode = True
        return True

    def do_q(self, arg: str) -> bool:
        """Quit simulation"""
        self.session.abort = True
        return True
