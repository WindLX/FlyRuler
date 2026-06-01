import numpy as np
from fly_ruler_core import Compiler, CompilerSpec, System

from fly_ruler_std.backends import NumpyBackend
from fly_ruler_std.blocks.continous import StateSpace
from fly_ruler_std.integrator import EulerIntegrator
from fly_ruler_std.runtime.record import Recorder


def generate_sample_data():
    """生成用于 Plot 工具演示的示例数据"""
    print("=" * 60)
    print("生成 FlyRuler Plot 示例数据")
    print("=" * 60)
    print()

    # 构建一个二阶系统
    system = System(NumpyBackend, name="Demo System")

    # 添加状态空间模块
    ss = system.add_block(
        StateSpace,
        name="plant",
        config=StateSpace.Config(xdim=2, udim=1, ydim=1),
    )

    system.add_input("control_input", dim=ss.u.dim)
    system.connect(system.control_input, ss.u)
    system.add_output("position", dim=ss.y.dim)
    system.connect(ss.y, system.position)

    # 系统矩阵 - 阻尼振荡器
    omega = 2.0  # 固有频率
    zeta = 0.3  # 阻尼比
    A = np.array([[0.0, 1.0], [-(omega**2), -2 * zeta * omega]])
    B = np.array([[0.0], [1.0]])
    C = np.array([[1.0, 0.0]])
    D = np.array([[0.0]])

    # 编译模型
    model = Compiler(CompilerSpec(integrator_cls=EulerIntegrator, dt=0.01)).compile(
        system=system
    )

    # 仿真参数
    batch_size = 3  # 三个不同的初始条件
    steps = 500  # 5秒仿真（dt=0.01）
    dt = 0.01

    # 预分配数组
    x_batch = np.zeros((batch_size, steps, 2))
    y_batch = np.zeros((batch_size, steps, 1))
    u_batch = np.zeros((batch_size, steps, 1))
    times = np.arange(steps) * dt

    print("仿真配置:")
    print(f"  - 批次数: {batch_size}")
    print(f"  - 时间步数: {steps}")
    print(f"  - 采样周期: {dt}s")
    print(f"  - 总时长: {steps * dt}s")
    print()

    # 运行所有批次
    for batch_idx in range(batch_size):
        print(f"运行 Batch {batch_idx}...")

        # 不同的初始位置
        x0 = np.array([1.0 + batch_idx * 0.5, 0.0])
        x = model.build_x({ss.x.path: x0})
        xd = model.build_xd()
        p = model.build_p({ss.A.path: A, ss.B.path: B, ss.C.path: C, ss.D.path: D})

        # 不同的控制输入
        discrete_fn = model.discrete_fn

        for step_idx in range(steps):
            t = step_idx * dt

            # 阶跃输入，不同批次不同幅值
            u_value = 1.0 + batch_idx * 0.5 if t > 1.0 else 0.0
            u = model.build_u(
                {system.control_input.path: model.backend.scalar(u_value)}
            )

            # 存储数据
            x_batch[batch_idx, step_idx] = model.backend.asarray(x)
            u_batch[batch_idx, step_idx] = model.backend.asarray(u)

            # 执行一步
            x_next, xd_next, y, mon = discrete_fn(model.backend.scalar(t), x, xd, u, p)

            y_batch[batch_idx, step_idx] = model.backend.asarray(y)

            x = x_next
            xd = xd_next

    # 保存数据
    print()
    print("保存数据到 ./results_plot_demo_data ...")
    recorder = Recorder(model, output_dir="./results_plot_demo_data")
    recorder.record_batch(
        times=times,
        x=x_batch,
        y=y_batch,
        u=u_batch,
    )
    recorder.save()


if __name__ == "__main__":
    generate_sample_data()
