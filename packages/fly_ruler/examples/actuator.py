# main.py

import numpy as np
from fly_ruler.runtime.executor import Executor
from fly_ruler.backends import JAXBackend, CasADiBackend, NumpyBackend
from fly_ruler.core import System
from fly_ruler.blocks.actuator.simple import SimpleActuator


# 1. 构建系统
def build_sys():
    sys = System(NumpyBackend, "ActuatorTest")
    act = SimpleActuator(
        NumpyBackend, "act1", config=SimpleActuator.Config(adim=1, is_trim=False)
    )
    sys.add_block(act).expose_input("act1", "cmd", "cmd_in").expose_output(
        "act1", "pos", "pos_out"
    )
    return sys


# 2. 定义输入回调 (闭环/开环控制逻辑)
def input_policy(t: float, y: dict) -> dict:
    # 0.5Hz 正弦波输入
    cmd = 1.0 * np.sin(2 * np.pi * 0.5 * t)
    return {"cmd_in": cmd}  # 返回 list 或 numpy


def termination_policy(
    t: float,
    u: dict[str, np.ndarray],
    x: dict[str, np.ndarray],
    xd: dict[str, np.ndarray],
    y: dict[str, np.ndarray],
) -> bool:
    # 运行到 10 秒时终止
    return t >= 10.0


if __name__ == "__main__":
    sys = build_sys()

    # 3. 初始化 Executor
    sim = Executor(
        system=sys,
        backend=NumpyBackend,
        dt=0.01,
        integrator="rk4",
        output_dir="./sim_data",
    )

    # 4. 设置参数
    sim.set_params(
        {
            "act1.gain": [20.0],
            "act1.rate_limit": [100.0],
            "act1.position_lower": [-10.0],
            "act1.position_upper": [10.0],
        }
    )

    # 5. 绑定输入策略
    sim.set_input_callback(input_policy)
    sim.set_termination_callback(termination_policy)

    # 6. 运行
    sim.run(t_end=25.0)

    # 7. 导出数据
    sim.save_parquet("actuator_sine_wave.parquet")

    # 8. 简单查看 (Polars)
    df = sim.get_dataframe()
    print(df.head())
