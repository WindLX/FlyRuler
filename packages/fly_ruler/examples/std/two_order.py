"""二阶系统仿真示例 (Signal-first API)。

运行：在仓库根目录执行 ``python packages/fly_ruler/examples/std/two_order.py``，
记录写入当前目录下的 ``./results``（该目录已被 git 忽略）。
预期：自然频率 omega=2.0 rad/s、阻尼比 zeta=0.3 的二阶系统在 t>1 s 后承受
幅值 1.0 的阶跃输入，输出位置平滑上升并带超调；运行结束后 ``results`` 目录出现
记录文件，可用 Loader 回读。
"""

import fly_ruler_core as fr
import numpy as np
from fly_ruler_std.blocks.continous import StateSpace
from fly_ruler_std.runtime.record import Recorder


def main():
    # 二阶系统参数：omega 是自然频率（rad/s），zeta 是阻尼比（无量纲）。
    omega = 2.0
    zeta = 0.3
    # 状态空间形式为 x_dot = A x + B u、y = C x + D u，状态是 [位置, 速度]。
    A_np = np.array([[0.0, 1.0], [-(omega**2), -2 * zeta * omega]])
    B_np = np.array([[0.0], [1.0]])
    C_np = np.array([[1.0, 0.0]])
    D_np = np.array([[0.0]])

    # #region std-1
    # 系统只暴露一个输入 control_input 和一个输出 position，内部用 StateSpace 块。
    @fr.system
    def Sys():
        u = fr.input("control_input", (1,))
        ss = StateSpace("plant", StateSpace.Config(xdim=2, udim=1, ydim=1))
        u >> ss.u
        fr.export(position=ss.y)

    # rk4 积分、步长 0.01 s，最后编译成默认后端可执行的模型。
    compiler = fr.Compiler(fr.CompilerSpec(integrator="rk4", dt=0.01))
    model = compiler.compile(Sys.build("Sys"))

    # 参数与状态按完整路径装入：plant 块的 A/B/C/D 以及初值 x=[1, 0]。
    p = model.p.build({"A": A_np, "B": B_np, "C": C_np, "D": D_np})
    x = model.x.build({"x": np.array([1.0, 0.0])})
    xd = model.xd.build()
    # #endregion std-1

    # #region std-2
    # 仿真 5 s 共 500 步，Recorder 把每步的 x/y/u 写入 ./results。
    T = 5.0
    steps = int(T / 0.01)
    recorder = Recorder(model, output_dir="./results")

    for i in range(steps):
        t = i * 0.01
        # 前 1 s 输入为 0，之后给 1.0 的阶跃，便于观察上升时间与超调。
        u_val = 1.0 if t > 1.0 else 0.0
        u = model.u.build({"control_input": u_val})
        x, xd, y, effects = model.discrete_fn(t, x, xd, u, p)
        x = x
        y = y
        recorder.record(
            step=i,
            time=t,
            x=x,
            y=y,
            u=u,
            batch_idx=0,
        )

    # 逐个状态推进后一次性落盘，路径相对当前工作目录。
    recorder.save()


# #endregion std-2


if __name__ == "__main__":
    main()
