"""新的 Recorder API 示例 - 高效的数据记录"""

import numpy as np
from fly_ruler_core import Compiler, CompilerSpec
from fly_ruler_core.core import System

from fly_ruler_std.backends import NumpyBackend
from fly_ruler_std.blocks.continous import StateSpace
from fly_ruler_std.integrator import EulerIntegrator
from fly_ruler_std.runtime.recorder import Recorder


def example_step_by_step():
    """示例1：逐步记录 - 在每一步仿真后立即记录"""
    print("=== 示例1: 逐步记录 ===")

    # 构建和编译模型
    system = System(NumpyBackend, name="SS System")
    ss = system.add_block(
        StateSpace,
        name="ss",
        config=StateSpace.Config(xdim=2, udim=1, ydim=1),
    )
    system.expose_input("input_u", ss.u)
    system.expose_output("output_y", ss.y)

    A = np.array([[0.0, 1.0], [-2.0, -3.0]])
    B = np.array([[0.0], [1.0]])
    C = np.array([[1.0, 0.0]])
    D = np.array([[0.0]])

    model = Compiler(CompilerSpec(integrator_cls=EulerIntegrator, dt=0.1)).compile(
        system=system
    )

    # 初始化
    p = model.build_p({ss.A.path: A, ss.B.path: B, ss.C.path: C, ss.D.path: D})
    x = model.build_x({ss.x.path: model.backend.ones((2,))})
    xd = model.build_xd()
    u = model.build_u({system.input_u.path: model.backend.scalar(1.0)})

    # 创建Recorder
    recorder = Recorder(model, output_dir="./results_step")

    # 仿真循环
    step_fn = model.discrete_fn
    steps = 100

    for i in range(steps):
        t = i * 0.1

        # 执行一步
        x_next, xd_next, y, mon = step_fn(model.backend.scalar(t), x, xd, u, p)

        # 直接传入 Symbol，Recorder 会自动转换为 numpy array
        recorder.record(
            step=i,
            time=t,
            x=x,
            y=y,
            u=u,
        )

        x = x_next
        xd = xd_next

    # 保存
    recorder.save()

    # 查看结果
    df = recorder.get_dataframe()
    print(f"记录了 {len(df)} 条数据")
    print(f"列名: {df.columns}")
    print(df.head(5))
    print()


def example_batch_recording():
    """示例2：批量记录 - 仿真后一次性记录所有数据"""
    print("=== 示例2: 批量记录 ===")

    # 构建和编译模型
    system = System(NumpyBackend, name="SS System")
    ss = system.add_block(
        StateSpace,
        name="ss",
        config=StateSpace.Config(xdim=2, udim=1, ydim=1),
    )
    system.expose_input("input_u", ss.u)
    system.expose_output("output_y", ss.y)

    A = np.array([[0.0, 1.0], [-2.0, -3.0]])
    B = np.array([[0.0], [1.0]])
    C = np.array([[1.0, 0.0]])
    D = np.array([[0.0]])

    model = Compiler(CompilerSpec(integrator_cls=EulerIntegrator, dt=0.1)).compile(
        system=system
    )

    # 运行3个不同初始条件的批次
    batch_size = 3
    steps = 100
    dt = 0.1

    # 预分配数组存储所有数据
    x_batch = np.zeros((batch_size, steps, 2))
    y_batch = np.zeros((batch_size, steps, 1))
    u_batch = np.zeros((batch_size, steps, 1))
    times = np.arange(steps) * dt

    # 运行所有批次
    for batch_idx in range(batch_size):
        # 不同的初始状态
        x0 = np.array([1.0 + batch_idx, 0.0])
        x = model.build_x({ss.x.path: x0})
        xd = model.build_xd()

        p = model.build_p({ss.A.path: A, ss.B.path: B, ss.C.path: C, ss.D.path: D})
        u = model.build_u({system.input_u.path: model.backend.scalar(1.0)})

        step_fn = model.discrete_fn

        # 仿真这个批次
        for step_idx in range(steps):
            t = model.backend.scalar(step_idx * dt)

            # 存储数据（使用 backend.asarray 转换）
            x_batch[batch_idx, step_idx] = model.backend.asarray(x)
            u_batch[batch_idx, step_idx] = model.backend.asarray(u)

            x_next, xd_next, y, mon = step_fn(t, x, xd, u, p)

            y_batch[batch_idx, step_idx] = model.backend.asarray(y)

            x = x_next
            xd = xd_next

    # 一次性批量记录所有数据（无需循环！）
    recorder = Recorder(model, output_dir="./results_batch")
    recorder.record_batch(
        times=times,
        x=x_batch,
        y=y_batch,
        u=u_batch,
    )

    recorder.save()

    df = recorder.get_dataframe()
    print(f"批量记录了 {len(df)} 条数据 ({batch_size} batches × {steps} steps)")
    print(f"列名: {df.columns}")
    print(df.head(5))
    print()


if __name__ == "__main__":
    example_step_by_step()
    example_batch_recording()
    print("✅ 所有示例完成！")
