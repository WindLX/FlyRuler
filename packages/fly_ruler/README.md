这是基于我们目前为止的架构设计整理的 **FlyRuler 开发规范文档 (v1.0)**。

该文档旨在指导开发者如何编写高质量、可移植、可序列化的仿真组件。

---

# FlyRuler 开发规范文档 (v1.0)

## 1. 概述 (Overview)

FlyRuler 是一个基于组件的、双后端兼容（CasADi/JAX）的飞行仿真建模框架。为了确保模型能被正确编译、序列化以及生成高效代码，所有开发必须遵循以下规范。

核心原则：
1.  **后端无关性 (Backend Agnostic)**：绝不直接使用 `numpy`、`casadi` 或 `jax` 库函数进行数学运算，必须通过 `backend` 接口。
2.  **结构与计算分离**：`__init__` 只定义结构（内存分配），`compute_*` 定义计算逻辑。
3.  **扁平化架构**：禁止 Block 内部嵌套 System，复杂逻辑通过 Python 类的**组合 (Composition)** 实现。
4.  **可序列化**：所有 Block 必须能够通过 JSON 保存和重建。

---

## 2. Lib 开发规范 (Library Standards)

Lib 层提供纯数学或物理计算的工具函数，**不依赖 Block 生命周期**，**无状态**。

### 2.1 文件组织
*   **`flyruler/lib/units.py`**: 物理单位转换 (无 Backend 依赖)。
*   **`flyruler/lib/rotation.py`**: 纯数学旋转运算 (四元数、DCM、欧拉角)。
*   **`flyruler/lib/coordinates.py`**: 物理坐标系转换 (Body, NED, Wind, LLA)。
*   **`flyruler/lib/atmosphere.py`**: 环境模型。

### 2.2 编写规则
*   **✅ 必须接受 Backend**：除非是纯标量乘法（如单位转换），否则函数的第一个参数必须是 `backend: Type[MathBackend]`。
*   **✅ 泛型提示**：使用 `MathOptUnit` 进行类型提示。
*   **✅ 避免副作用**：Lib 函数应为纯函数 (Pure Function)，输入确定则输出确定。
*   **❌ 禁止 Numpy/JAX 混用**：函数内部禁止出现 `np.sin`, `jnp.cos`，必须使用 `backend.sin`, `backend.cos`。
*   **命名约定**：使用全称，物理意义优先。
    *   *Good*: `body_velocity_to_aero`
    *   *Bad*: `uvw2ab`

**示例**:
```python
def calculate_dynamic_pressure(backend: Type[MathBackend], rho: MathOptUnit, v: MathOptUnit) -> MathOptUnit:
    return 0.5 * rho * backend.power(v, 2)
```

---

## 3. Block 开发规范 (Block Standards)

Block 是仿真的原子单元。

### 3.1 构造函数 (`__init__`)
构造函数负责定义**拓扑结构**和**内存布局**。

*   **✅ 显式参数**：决定 Block 结构（维度、状态数）的变量必须作为参数传入。
*   **✅ 记录参数 (序列化关键)**：必须调用 `self._record_init_args(**locals())`。
*   **✅ 兼容 List 输入**：矩阵/向量参数的类型提示应包含 `list`，并在内部转换为 `np.ndarray` (为了 JSON 反序列化兼容)。
*   **✅ 声明端口与状态**：使用 `declare_input`, `declare_output`, `declare_state`, `declare_param`。
*   **❌ 禁止复杂计算**：不要在 `__init__` 里做求解方程等耗时操作。

**代码模版**:
```python
class MyBlock(Block[MathOptUnit]):
    def __init__(self, matrix_a: np.ndarray | list, name="my_block"):
        super().__init__(name)
        # 1. 记录参数 (必须在第一步)
        self._record_init_args(matrix_a=matrix_a)
        
        # 2. 类型标准化 (List -> Numpy)
        matrix_a = np.array(matrix_a, dtype=float)
        
        # 3. 声明结构
        self.declare_param("A", shape=matrix_a.shape, default=matrix_a)
        self.declare_state("x", shape=(2,), manifold="euclidean")
```

### 3.2 状态声明 (`declare_state`)
*   **流形标记 (`manifold`)**：
    *   普通状态（位置、速度）：使用默认值 `"euclidean"`。
    *   **四元数**：必须标记为 `manifold="quaternion"`。这会通知积分器在每一步后执行归一化，防止数值漂移。
    *   *示例*: `self.declare_state("q", shape=(4,), manifold="quaternion")`

### 3.3 计算方法 (`compute_*`)
所有计算方法接收统一签名：`(t, x, xd, u, p, backend)`。

*   **`compute_dynamics`**:
    *   仅用于计算连续状态导数 $\dot{x}$。
    *   **必须**返回所有已声明状态 (`declare_state`) 的导数，遗漏会导致编译错误。
*   **`compute_outputs`**:
    *   计算代数输出 $y$。
*   **`compute_next_step`**:
    *   仅用于更新离散状态 $x_d[k] \to x_d[k+1]$ (如延迟模块、离散控制器)。

### 3.4 直通特性 (`is_direct_feedthrough`)
*   如果在 `__init__` 中设置 `super().__init__(..., is_direct_feedthrough=False)`：
    *   表示输出 $y$ **不依赖** 当前输入 $u$ (通常依赖于状态 $x$)。
    *   **作用**：可以打破代数环 (Algebraic Loop)。Memory Block, Delay Block, RigidBody (输出位置/速度) 通常设为 False。
    *   默认值为 `True`。

### 3.5 探针 (`probe`)
*   **用途**：记录不属于 Output 但调试需要的中间变量。
*   **约束**：必须在无条件的分支中调用，或保证每次 step 都会被调用。
*   *示例*: `self.probe("alpha_deg", backend.degrees(alpha))`

---

## 4. 坐标系与物理约定 (Conventions)

### 4.1 坐标系 (Frames)
*   **NED (North-East-Down)**: 惯性导航系。$Z$ 轴指向地心。
*   **BODY (Front-Right-Down)**: 机体坐标系。$X$ 指向前， $Y$ 指向右，$Z$ 指向下。
*   **WIND**: 气流坐标系。定义了攻角 $\alpha$ 和侧滑角 $\beta$。

### 4.2 姿态表示 (Attitude)
*   **四元数 (Quaternion)**: 这里的标准是 **Scalar First** $[w, x, y, z]$ (实部在前)。
    *   定义为 **Body to NED** 的旋转 (即 $q_{bn}$)。
*   **欧拉角 (Euler Angles)**: 旋转顺序 **Z-Y-X** (Yaw $\to$ Pitch $\to$ Roll)。单位统一为 **弧度 (Radians)**。

### 4.3 单位 (Units)
*   **内部计算**：强制使用 **SI 单位** (m, kg, s, rad, N, Pa)。
*   **接口定义**：可以在 `declare_*` 的 `unit` 字段中标注英制单位，但要在 `compute` 函数的第一行使用 `flyruler.lib.units` 转为 SI。

---

## 5. 最佳实践示例 (The "Golden" Block)

```python
from typing import Type
import numpy as np
from flyruler.core.block import Block
from flyruler.core.backend import MathBackend
from flyruler.core.types import MathOptUnit
from flyruler.lib import units

class SimpleMassSpring(Block[MathOptUnit]):
    """
    Standard Mass-Spring-Damper System.
    """
    def __init__(self, k: float, c: float, mass: float = 1.0, name="mass_spring"):
        # 1. 调用父类
        super().__init__(name)
        # 2. 记录构造参数
        self._record_init_args(k=k, c=c, mass=mass)

        # 3. 声明接口 (单位仅作文档，内部均转为 SI)
        self.declare_input("force_lbf", shape=(1,), unit="lbf", desc="External force")
        self.declare_output("pos_ft", shape=(1,), unit="ft", desc="Position")
        
        # 4. 声明状态 (二阶系统)
        self.declare_state("pos", shape=(1,), unit="m", manifold="euclidean")
        self.declare_state("vel", shape=(1,), unit="m/s", manifold="euclidean")

        # 5. 声明参数
        self.declare_param("k", shape=(1,), default=k) # Stiffness
        self.declare_param("c", shape=(1,), default=c) # Damping
        self.declare_param("m", shape=(1,), default=mass)

    def compute_derivatives(self, t, x, xd, u, p, backend: Type[MathBackend]):
        # 1. 单位转换 (Input -> SI)
        f_newton = units.Force.lbf_to_n(u["force_lbf"])
        
        # 2. 提取状态与参数
        pos = x["pos"]
        vel = x["vel"]
        k, c, m = p["k"], p["c"], p["m"]

        # 3. 物理方程: F - kx - cv = ma
        acc = (f_newton - k * pos - c * vel) / m
        
        # 4. 探针 (用于调试加速度)
        self.probe("acc_g", acc / 9.81)

        # 5. 返回导数
        return {"pos": vel, "vel": acc}

    def compute_outputs(self, t, x, xd, u, p, backend: Type[MathBackend]):
        # 1. 单位转换 (SI -> Output)
        pos_ft = units.Length.m_to_ft(x["pos"])
        return {"pos_ft": pos_ft}
```