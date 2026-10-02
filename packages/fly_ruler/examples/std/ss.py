"""StateSpace 仿真示例 (Signal-first API)。

运行：``python packages/fly_ruler/examples/std/ss.py``，不需要命令行参数。
预期：每步打印一行 Time / State / Output，末行时间为 9.9 s，
状态约为 ``[0.49997, 2.66e-05]``；位置通道从 0 单调收敛到稳态 0.5，
速度通道先升后衰减到 0，对应这个二阶环节的单位阶跃响应。

被控对象是直接给定矩阵的状态空间环节，本例只跑 numpy 默认后端，
用来演示 Signal-first 的组件装配与逐步推进循环。
"""

import fly_ruler_core as fr
import numpy as np
from fly_ruler_std.blocks.continous import StateSpace


def main():
    # 连续状态空间 x' = A x + B u，y = C x + D u。
    # A 对应的特征多项式为 s² + 3s + 2，极点 -1 与 -2 都在左半平面；
    # B 把输入加到速度通道，C 只观测位置，D = 0 表示无直接传递项。
    A = np.array([[0.0, 1.0], [-2.0, -3.0]])
    B = np.array([[0.0], [1.0]])
    C = np.array([[1.0, 0.0]])
    D = np.array([[0.0]])

    # @fr.system 声明顶层系统：根输入 input_u 送入名为 ss 的 StateSpace
    # 组件，再把该组件的 y 导出为 output_y。声明里的名字决定完整路径，
    # 例如矩阵参数是 Root.ss::A，根输入是 Root::input_u。
    @fr.system
    def Sys():
        u = fr.input("input_u", (1,))
        # 一维输入、二维状态、一维输出的二阶环节。
        ss = StateSpace("ss", StateSpace.Config(xdim=2, udim=1, ydim=1))
        u >> ss.u
        fr.export(output_y=ss.y)

    # 用显式欧拉积分，步长 dt = 0.1 s；dt 同时是状态推进周期。
    compiler = fr.Compiler(fr.CompilerSpec(integrator="euler", dt=0.1))
    model = compiler.compile(Sys.build("Sys"))

    # 矩阵是参数，按完整路径以嵌套列表给出；这里四个矩阵都显式赋值，
    # 其余未列出的参数沿用 Block 声明中的默认值。
    p = model.p.build(
        {"Root.ss::A": A, "Root.ss::B": B, "Root.ss::C": C, "Root.ss::D": D}
    )
    # x 与 xd 都取零初值；u 是长度 1 的常值输入，相当于幅值为 1 的阶跃。
    x = model.x.build()
    xd = model.xd.build()
    u = model.u.build({"input_u": np.array([1.0])})

    # 仿真时长 10 s，按 dt = 0.1 s 切成 100 步。
    T = 10.0
    steps = int(T / 0.1)
    for i in range(steps):
        t = i * 0.1
        # discrete_fn returns (x_next, xd_next, y, effects) for one step
        # 一个步内先求导数与输出，再更新连续状态；effects 本步未使用。
        x, xd, y, effects = model.discrete_fn(t, x, xd, u, p)
        # 解包得到的 x 已经是本步新状态，直接留作下一步的输入。
        x = x
        # read 不带 by="path" 时按变量名返回字典：状态键为 x，
        # 输出键为 export 中声明的名字 output_y。
        x_map = model.x.read(x)
        y_map = model.y.read(y)
        print(
            f"Time: {i * 0.1:.1f} s, State: {x_map['x']}, Output: {y_map['output_y']}"
        )


if __name__ == "__main__":
    main()
