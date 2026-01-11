from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, Type

from fly_ruler.compiler import CompiledModel
from fly_ruler.core import MathBackend, Mou
from .breakpoints import Breakpoint
from .ui import FrdbUI


@dataclass
class DebugContext(Generic[Mou]):
    """当前仿真帧的上下文快照"""

    t: float
    x: dict[str, Mou]
    u: dict[str, Mou]
    p: dict[str, Mou]
    y: dict[str, Mou]
    # 扁平向量引用，用于修改数据
    x_flat: Mou
    p_flat: Mou
    u_flat: Mou


class DebuggerSession(Generic[Mou]):
    def __init__(
        self,
        model: CompiledModel[Mou],
        backend: Type[MathBackend[Mou]],
    ):
        self.model = model
        self.backend = backend
        self.breakpoints: list[Breakpoint] = []
        self.ui = FrdbUI(self)

        self.step_mode = False  # 单步模式
        self.abort = False  # 退出标志

        # 当前上下文缓存
        self._ctx: DebugContext | None = None

    def add_breakpoint(self, bp: Breakpoint):
        self.breakpoints.append(bp)

    def check_stop(
        self,
        t: float,
        x_flat: Mou,
        u_flat: Mou,
        p_flat: Mou,
        y_flat: Mou,
    ) -> tuple[bool, Mou, Mou]:
        """在每一帧仿真结束时调用此方法"""

        # 1. 快速构建上下文 (Lazy load 更好，这里为了简单全量构建)
        # 注意: 这里的 unflatten 操作会有开销，但在调试模式下可以接受
        x_map = self.model.x_layout.unflatten_structure(self.backend, x_flat)
        u_map = self.model.u_layout.unflatten_structure(self.backend, u_flat)
        p_map = self.model.p_layout.unflatten_structure(self.backend, p_flat)
        y_map = self.model.y_layout.unflatten_structure(self.backend, y_flat)

        # 转为 float/numpy 以便人类阅读 (Backend Agnostic -> Python)
        # 这里需要一个辅助函数把 CasADi/JAX 数组转为 numpy/float

        self._ctx = DebugContext(
            t=t,
            x=x_map,
            u=u_map,
            p=p_map,
            y=y_map,
            x_flat=x_flat,
            p_flat=p_flat,
            u_flat=u_flat,
        )

        # 2. 检查条件
        should_stop = self.step_mode
        if not should_stop:
            for bp in self.breakpoints:
                if bp.should_break(self._ctx):
                    print(f"\n[frdb] Breakpoint hit: {bp}")
                    should_stop = True
                    break

        # 3. 进入交互界面
        if should_stop:
            self.step_mode = False  # 重置单步
            self.ui.cmdloop()  # 阻塞在这里，直到用户输入 'c'

        return self.abort, self._ctx.x_flat, self._ctx.p_flat

    # --- API 供 UI 调用 ---

    def get_value(self, path: str):
        assert self._ctx is not None, "No active debug context."

        # 简单查找: 先找 x, 再找 p, u, y
        if path in self._ctx.x:
            return self._ctx.x[path]
        if path in self._ctx.p:
            return self._ctx.p[path]
        if path in self._ctx.u:
            return self._ctx.u[path]
        if path in self._ctx.y:
            return self._ctx.y[path]
        return None

    def set_value(self, path: str, value: float):
        assert self._ctx is not None, "No active debug context."

        # 这是一个难点：我们需要修改 flat vector
        # 1. 确定 path 属于哪个 layout
        layout = None
        target_vec = None

        if self.model.x_layout.contains(path):
            layout = self.model.x_layout
            target_vec = self._ctx.x_flat
        elif self.model.p_layout.contains(path):
            layout = self.model.p_layout
            target_vec = self._ctx.p_flat
        elif self.model.u_layout.contains(path):
            layout = self.model.u_layout
            target_vec = self._ctx.u_flat
        else:
            # 不支持修改 y
            print(f"[frdb] Warning: Cannot set value for '{path}', not in x, p, or u.")
            return

        if layout:
            sl = layout.get_slice(path)
            # 2. 修改 flat vector 的对应切片
            # 注意：这里假设 value 是标量，如果是数组需要扩展
            target_vec = self.backend.update_at(
                target_vec, sl, self.backend.vector([value])
            )
            # 3. 更新上下文缓存
            if layout == self.model.x_layout:
                self._ctx.x[path] = self.backend.vector([value])
                self._ctx.x_flat = target_vec
            elif layout == self.model.p_layout:
                self._ctx.p[path] = self.backend.vector([value])
                self._ctx.p_flat = target_vec
            elif layout == self.model.u_layout:
                self._ctx.u[path] = self.backend.vector([value])
                self._ctx.u_flat = target_vec
