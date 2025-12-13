import time
from typing import Type

import numpy as np
import matplotlib.pyplot as plt

# --- 导入后端 ---
import casadi as ca
import jax

# --- 导入 FlyRuler 框架 ---
from fly_ruler.core import Block, System, MathBackend
from fly_ruler.compiler import Compiler
from fly_ruler.backends import CasADiBackend, JAXBackend
from fly_ruler.utils import SystemSerializer

# ==========================================
# 1. 定义模型 (User Definition Layer)
# ==========================================


class DynamicGainBlock(Block):
    """
    一阶惯性增益环节:
    dx/dt = (u - x) / tau
    y = K * x
    """

    def __init__(self, name: str = "gain_block"):
        super().__init__(name, is_direct_feedthrough=False)

        # 声明端口
        self.declare_input("u", shape=(1,), unit="rad", desc="Input signal")
        self.declare_output("y", shape=(1,), unit="rad", desc="Amplified output")

        # 声明状态 (注意: 默认 manifold="euclidean")
        self.declare_state("x", shape=(1,), unit="rad", desc="Internal state")

        # 声明参数
        self.declare_param("K", shape=(1,), default=10.0, desc="Gain")
        self.declare_param("tau", shape=(1,), default=0.5, desc="Time constant")

    def compute_derivatives(self, backend: type[MathBackend], t, x, xd, u, p):
        # 提取变量 (注意: x, u, p 都是字典)
        val_u = u["u"]
        val_x = x["x"]
        val_tau = p["tau"]

        # 核心物理方程
        dx = (val_u - val_x) / val_tau

        # 使用 Probe 记录中间变量 'error'
        # 即使在 JAX 中，这也将被正确编译为 monitor 输出的一部分
        error = val_u - val_x
        self.probe("error", error)

        return {"x": dx}

    def compute_outputs(self, backend: type[MathBackend], t, x, xd, u, p):
        val_x = x["x"]
        val_K = p["K"]

        # 输出方程
        y = val_K * val_x
        return {"y": y}


# ==========================================
# 2. 构建系统 (System Construction)
# ==========================================


def build_system():
    # 创建顶层系统
    sys = System("TopSys")

    # 实例化子模块
    gain_blk = DynamicGainBlock("dyn_gain")
    sys.add_block(gain_blk)

    # 暴露输入输出 (将子模块的端口映射到系统边界)
    sys.expose_input("dyn_gain", "u", alias="in")
    sys.expose_output("dyn_gain", "y", alias="out")

    return sys


# ==========================================
# 3. 仿真运行逻辑 (Execution)
# ==========================================


def run_simulation(bk: Type[MathBackend], sys, steps=100, dt=0.01):
    print(f"\n[{bk.__name__}] Compiling...")

    # --- A. 编译 ---
    compiler = Compiler(sys)
    start_t = time.time()
    # 使用 RK4 积分器，步长 0.01s
    model = compiler.compile(bk, dt=dt, method="rk4")
    model.graph.draw("compiled_system.svg")
    print(f"[{bk.__name__}] Compiled in {time.time() - start_t:.4f}s")

    # --- B. 准备初始数据 (Flattening) ---
    # 使用 Layout 将结构化数据转为扁平向量

    # 初始状态 x0 = 0
    x_struct = {"dyn_gain.x": bk.vector([0.0])}
    x_flat = model.build_x(x_struct)

    # 离散状态 xd (无)
    xd_flat = model.build_xd({})

    # 参数 P (K=5.0, tau=0.2)
    p_struct = {
        "dyn_gain.K": bk.vector([5.0]),
        "dyn_gain.tau": bk.vector([0.2]),
    }
    p_flat = model.build_p(p_struct)

    # --- C. JAX 特有的 JIT 优化 ---
    step_fn = model.discrete_fn
    if "casadi" in bk.__name__.lower():
        print(f"[{bk.__name__}] CasADi Function ready.")
        # model.export_c_code("casadi_model_step.c")
        step_fn = model.export_casadi_function("step_fn", target="discrete")
    elif "jax" in bk.__name__.lower():
        print(f"[{bk.__name__}] JIT Compiling step function...")
        # JIT 编译离散步进函数，这将包含整个 RK4 展开
        step_fn = model.jit(target="discrete")
        # 触发一次编译
        dummy_u = bk.zeros((model.u_layout.total_size,))
        dummy_t = bk.vector([0.0])
        _ = step_fn(dummy_t, x_flat, xd_flat, dummy_u, p_flat)
        print(f"[{bk.__name__}] JIT Done.")

    # --- D. 仿真循环 ---
    ts = []
    ys = []
    monitors = []

    curr_x = x_flat
    curr_xd = xd_flat
    curr_t = bk.vector([0.0])

    print(f"[{bk.__name__}] Running Simulation ({steps} steps)...")
    sim_start = time.time()

    for i in range(steps):
        t_val = i * dt
        # 构造阶跃输入: t < 0.2s -> u=0, t >= 0.2s -> u=1.0
        u_val = 1.0 if t_val >= 0.2 else 0.0

        # 将输入打包
        u_struct = {"in": bk.vector([u_val])}
        u_flat = model.build_u(u_struct)

        # !!! 调用编译好的离散函数 !!!
        # (x_next, xd_next, y_curr, mon_curr)
        next_x, next_xd, curr_y, curr_mon = step_fn(
            curr_t, curr_x, curr_xd, u_flat, p_flat
        )

        # 记录数据 (需要转回 numpy float)
        ts.append(t_val)
        ys.append(bk.to_float(curr_y[0]))  # 假设只有一个输出

        # 解析 Monitor (Probe)
        # unflatten 返回的是 backend 类型的字典，需要进一步转 float
        mon_struct = model.get_monitor(curr_mon)
        # 这里的 key 是 "dyn_gain.error"
        monitors.append(bk.to_float(mon_struct["dyn_gain.error"]))

        # 更新状态
        curr_x = next_x
        curr_xd = next_xd
        curr_t = bk.vector([t_val + dt])

    print(f"[{bk.__name__}] Sim finished in {time.time() - sim_start:.4f}s")
    return ts, ys, monitors


# ==========================================
# 4. 主程序入口
# ==========================================

if __name__ == "__main__":
    system = build_system()
    sys_json = SystemSerializer.to_json(system, indent=2)
    print("Serialized System JSON:")
    print(sys_json)

    # 1. 运行 CasADi 仿真
    t_ca, y_ca, err_ca = run_simulation(CasADiBackend, system)

    # 2. 运行 JAX 仿真
    t_jax, y_jax, err_jax = run_simulation(JAXBackend, system)

    # 3. 验证与绘图
    # 理论上两个后端结果应该几乎完全一致 (数值误差级别)
    diff = np.abs(np.array(y_ca) - np.array(y_jax))
    print(f"\nMax difference between backends: {np.max(diff):.2e}")

    plt.figure(figsize=(10, 6))

    plt.subplot(2, 1, 1)
    plt.title("System Output (y)")
    plt.plot(t_ca, y_ca, "b-", linewidth=2, label="CasADi Output")
    plt.plot(t_jax, y_jax, "r--", linewidth=2, label="JAX Output")
    plt.ylabel("Value")
    plt.legend()
    plt.grid(True)

    plt.subplot(2, 1, 2)
    plt.title("Probe: Internal Error (u - x)")
    plt.plot(t_ca, err_ca, "g-", label="Error Signal")
    plt.xlabel("Time (s)")
    plt.ylabel("Error")
    plt.grid(True)

    plt.tight_layout()
    plt.show()
