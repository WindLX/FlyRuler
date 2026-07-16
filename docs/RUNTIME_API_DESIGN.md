# FlyRuler 运行时 API 设计文档

> 版本：v1.0  
> 范围：编译后用户与模型交互的 API  
> 核心追求：**向量化运行，语义化访问**

---

## 目录

1. [设计哲学](#1-设计哲学)
2. [核心抽象](#2-核心抽象)
3. [编译入口](#3-编译入口)
4. [语义化接口](#4-语义化接口)
5. [仿真接口](#5-仿真接口)
6. [结果访问](#6-结果访问)
7. [完整使用流程](#7-完整使用流程)
8. [与现有 API 的差异](#8-与现有-api-的差异)

---

## 1. 设计哲学

### 1.1 向量化运行

生成后的代码只操作扁平向量。用户通过语义化接口在"结构化端口名"和"扁平向量"之间转换。

```python
# 底层：向量化函数
xdot, y, effects = model.continuous_fn(t, x_flat, u_flat, p_flat)

# 语义化：通过端口名操作
x0 = model.build_x(plant__x=1.0, plant__v=0.0)   # 从端口名构建向量
x_dict = model.get_x(x_flat)                       # 从向量解析端口值
```

### 1.2 语义化访问

编译报告保留了端口的完整元数据（名称、路径、维度、单位、描述）。运行时通过这份报告提供语义化接口：

```python
model.x.names       # ['plant::x', 'plant::v', 'controller::integral']
model.x.dims        # [(1,), (1,), (1,)]
model.x.units       # ['m', 'm/s', '']
model.x.manifolds   # ['Euclidean', 'Euclidean', 'Euclidean']
```

### 1.3 可调试性

用户应该能：
- 查看生成的代码文件（含 Jinja2 模板生成的源码）
- 理解编译报告中的调度顺序
- 在仿真过程中观察任意信号的值

---

## 2. 核心抽象

### 2.1 GeneratedModel

编译后的模型对象，用户的唯一交互入口。

```python
@dataclass
class GeneratedModel:
    """编译后的模型。"""

    # === 底层函数 ===
    continuous_fn: Callable   # (t, x_flat, xd_flat, u_flat, p_flat) -> (xdot_flat, xd_next_flat, y_flat, effects_flat)
    discrete_fn: Callable     # (t0, x0_flat, xd0_flat, u_flat, p_flat, steps) -> (x_next, xd_next, y, effects): Butcher tableau 单步积分
    constrain_fn: Callable    # (t, x_flat, xd_flat, u_flat, p_flat) -> x_constrained_flat

    # === 语义化接口 ===
    x: VariableSpace          # 连续状态
    xdot: VariableSpace       # 切空间速度
    xd: VariableSpace         # 离散状态
    p: VariableSpace          # 参数
    u: VariableSpace          # 输入
    y: VariableSpace          # 输出
    effects: VariableSpace    # effects

    # === 编译报告 ===
    report: CompilationReport

    # === 维度信息 ===
    n_x: int
    n_xdot: int
    n_xd: int
    n_p: int
    n_u: int
    n_y: int

    # === 生成的源代码（调试用）===
    source_code: str
    source_path: str | None
```

### 2.2 VariableSpace

变量空间提供语义化操作。

```python
@dataclass
class VariableSpace:
    """变量空间：一组信号的语义化接口。"""

    # 元数据
    names: list[str]           # 信号局部名（如 'x', 'v'）
    paths: list[str]           # 完整路径（如 'Root.plant::x'）
    dims: list[tuple[int, ...]]  # 各信号的维度
    dtypes: list[str]          # 各信号的数据类型
    units: list[str]           # 各信号的物理单位
    manifolds: list[str]       # 各信号的流形类型
    descriptions: list[str]    # 各信号的描述

    # 布局信息
    starts: list[int]          # 在扁平向量中的起始索引
    sizes: list[int]           # 在扁平向量中的大小
    total_size: int            # 总维度

    def build(self, **kwargs: np.ndarray) -> np.ndarray:
        """
        从端口名构建扁平向量。

        Examples
        --------
        >>> model.x.build(plant__x=1.0, plant__v=0.0)
        array([1., 0.])
        """

    def parse(self, flat: np.ndarray) -> dict[str, np.ndarray]:
        """
        从扁平向量解析端口值。

        Examples
        --------
        >>> model.x.parse(np.array([1., 0.]))
        {'plant::x': array([1.]), 'plant::v': array([0.])}
        """

    def get(self, flat: np.ndarray, name: str) -> np.ndarray:
        """从扁平向量中提取单个信号的值。"""

    def set(self, flat: np.ndarray, name: str, value: np.ndarray) -> np.ndarray:
        """设置扁平向量中单个信号的值（返回新向量）。"""

    def __getitem__(self, name: str) -> SignalInfo:
        """通过名称获取信号元数据。"""


@dataclass
class SignalInfo:
    """单个信号的元数据。"""
    name: str
    path: str
    dim: tuple[int, ...]
    dtype: str
    unit: str
    manifold: str
    description: str
    start: int
    size: int
```

---

## 3. 编译入口

### 3.1 Compiler.compile()

```python
class Compiler:
    """编译器。"""

    def __init__(
        self,
        backend: str = "numpy",
        *,
        save_source: bool = True,
        source_dir: str | None = None,
    ):
        """
        Parameters
        ----------
        backend : str
            目标后端："numpy", "casadi", "jax"
        save_source : bool
            是否保存生成的源代码文件
        source_dir : str, optional
            源代码保存目录。默认使用临时目录
        """

    def compile(
        self,
        builder: PyIrBuilder,
        resources: dict[str, Any] | None = None,
    ) -> GeneratedModel:
        """
        编译模型。

        Parameters
        ----------
        builder : PyIrBuilder
            由 @fr.system 构造的 builder
        resources : dict[str, Any], optional
            Resource 数据映射。键为 resource 路径，值为数据对象。
            如果未提供，从 builder 自动提取。

        Returns
        -------
        GeneratedModel
            编译后的模型

        Examples
        --------
        >>> builder = ClosedLoop()
        >>> model = fr.Compiler(backend="jax").compile(builder)
        >>> model.n_x
        6
        >>> model.x.names
        ['plant::x', 'plant::v', 'controller::integral']
        """
```

### 3.2 编译错误

```python
class CompilationError(Exception):
    """编译错误。"""

    def __init__(self, diagnostics: list[Diagnostic]):
        self.diagnostics = diagnostics

    def __str__(self) -> str:
        return f"Compilation failed with {len(self.diagnostics)} error(s):\n" + \
               "\n".join(f"  - {d.message}" for d in self.diagnostics)


@dataclass
class Diagnostic:
    """编译诊断信息。"""
    level: str          # "error" | "warning" | "info"
    message: str
    path: str | None    # 相关信号/端口路径
    line: int | None    # 源码行号（如果可用）
    suggestion: str | None  # 修复建议
```

---

## 4. 语义化接口

### 4.1 构建扁平向量

从端口名构建初始向量：

```python
# 连续状态
x0 = model.x.build(plant__x=1.0, plant__v=0.0)
# 或使用完整路径
x0 = model.x.build(**{"Root.plant::x": 1.0, "Root.plant::v": 0.0})

# 输入
u0 = model.u.build(ref=np.array([1.0, 2.0, 3.0]))

# 参数（使用默认值）
p0 = model.p.build()  # 使用所有 param 的默认值

# 参数（覆盖部分值）
p0 = model.p.build(plant__m=2000.0)  # 覆盖 plant.m，其余使用默认值
```

### 4.2 解析扁平向量

从仿真结果中解析信号值：

```python
# 解析状态
x_dict = model.get_x(x_flat)
# {'plant::x': array([1.2]), 'plant::v': array([0.5]), ...}

# 解析输出
y_dict = model.get_y(y_flat)
# {'y': array([1.2]), ...}

# 解析 effects
effects_dict = model.get_effects(effects_flat)
# {'ke': array([144.0]), 'speed': array([12.0]), ...}

# 直接访问单个信号
x_val = model.x.get(x_flat, "plant::x")
```

### 4.3 访问元数据

```python
# 查看所有信号
for name in model.x.names:
    info = model.x[name]
    print(f"{info.path}: dim={info.dim}, unit={info.unit}")

# 查看流形信息
for segment in model.plan.layout.manifold_segments_plan:
    print(segment.path, segment.representation, segment.storage_start, segment.storage_end, segment.tangent_start, segment.tangent_end)

# 查看编译报告
print(model.report.execution_order)
# ['Root.plant', 'Root.controller', 'Root._expr_1']
```

---

## 5. 仿真接口

### 5.1 单步仿真

```python
# 手动调用底层函数
xdot, xd_next, y, effects = model.continuous_fn(t, x_flat, xd_flat, u_flat, p_flat)
```

### 5.2 单步积分（discrete_fn）

``discrete_fn`` 直接执行单步 Butcher tableau 轨迹展开（内联积分器，无运行时依赖）：

```python
x_next, xd_next, y, effects = model.discrete_fn(
    t0=0.0,                    # 当前时间
    x0_flat=x0,                # 当前状态
    xd0_flat=xd0,              # 当前离散状态
    u_flat=u0,                 # 输入向量
    p_flat=p0,                 # 参数向量
)
# x_next: 下一步连续状态
# xd_next: 下一步离散状态
# y/effects: 下一步输出和 effects
```

积分器选择在编译时通过 `CompilerSpec.integrator` 指定：
```python
model = fr.Compiler(fr.CompilerSpec(dt=0.01, integrator="rk4")).compile(builder)
```

可用积分器：`euler`, `midpoint`, `heun`, `rk4`, `bogacki-shampine`, `dormand-prince_5`, `dormand-prince_8`。

### 5.3 SimulationResult

```python
@dataclass
class SimulationResult:
    """仿真结果。"""

    t: np.ndarray           # 时间序列，shape=(steps,)
    x: np.ndarray           # 状态序列，shape=(steps, n_x)
    y: np.ndarray | None    # 输出序列，shape=(steps, n_y)，如果 record_outputs=True
    effects: np.ndarray | None  # effects 序列，shape=(steps, n_effects)
    xd: np.ndarray | None   # 离散状态序列

    def get_x(self, model: GeneratedModel, name: str) -> np.ndarray:
        """提取指定状态信号的时间序列。"""
        info = model.x[name]
        return self.x[:, info.start:info.start + info.size]

    def get_y(self, model: GeneratedModel, name: str) -> np.ndarray:
        """提取指定输出信号的时间序列。"""
        info = model.y[name]
        return self.y[:, info.start:info.start + info.size]

    def get_effects(self, model: GeneratedModel, name: str) -> np.ndarray:
        """提取指定 effect 的时间序列。"""
        # ...

    def to_dataframe(self) -> pd.DataFrame:
        """转为 pandas DataFrame。"""
        # ...

    def save(self, path: str) -> None:
        """保存为 Parquet 文件。"""
        # ...
```

### 5.4 线性化

```python
# 在平衡点线性化
A, B, C, D = model.linearize(
    x_eq=x_eq,    # 平衡状态
    u_eq=u_eq,    # 平衡输入
    p=p0,         # 参数
)

# A: 状态 Jacobian, shape=(n_x, n_x)
# B: 输入 Jacobian, shape=(n_x, n_u)
# C: 输出 Jacobian, shape=(n_y, n_x)
# D: 前馈 Jacobian, shape=(n_y, n_u)
```

### 5.5 配平（Trim）

```python
x_trim, u_trim = model.trim(
    target_outputs={"y": np.array([10.0])},  # 目标输出
    fixed_states={"plant::x": 0.0},           # 固定某些状态
    guess_x=x0,                                # 初始猜测
    guess_u=u0,
)
```

---

## 6. 结果访问

### 6.1 保存和加载

```python
# 保存仿真结果
result.save("simulation_result.parquet")

# 加载仿真结果
result = fr.SimulationResult.load("simulation_result.parquet")
```

### 6.2 可视化

```python
# 使用 fly_ruler_plot 工具
from fly_ruler.plot import plot_time_series

plot_time_series(result, signals=["plant::x", "plant::v"])
```

---

## 7. 完整使用流程

### 7.1 NumPy 后端

```python
import fly_ruler as fr
import numpy as np


# === 1. 定义模型 ===
@fr.block
def Plant(m: float = 1.0, k: float = 1.0):
    x = fr.state("x", 1)
    v = fr.state("v", 1)
    f = fr.input("f", 1)
    m_p = fr.param("m", default=m)
    k_p = fr.param("k", default=k)

    fr.dynamics({x: v, v: (f - k_p * x) / m_p})
    fr.output("x", x)
    fr.output("v", v)


@fr.system
def ClosedLoop():
    ref = fr.input("ref", 1)
    plant = Plant(name="plant", m=2.0, k=10.0)
    ref >> plant.f
    fr.export(y=plant.x)


# === 2. 编译 ===
builder = ClosedLoop()
model = fr.Compiler(backend="numpy").compile(builder)

# === 3. 查看元数据 ===
print(f"n_x = {model.n_x}, n_u = {model.n_u}, n_y = {model.n_y}")
print(f"states: {model.x.names}")

# === 4. 初始化 ===
x0 = model.x.build(plant__x=1.0, plant__v=0.0)
u_fn = lambda t: model.u.build(ref=np.sin(t))
p0 = model.p.build()

# === 5. 单步积分 ===
x_next, xd_next, y, effects = model.discrete_fn(
    t0=0.0, x0_flat=x0, xd0_flat=xd0,
    u_flat=u0, p_flat=p0, 000,
)

# === 6. 分析结果 ===
# xs: 连续状态轨迹，ys: 输出轨迹
x_last = model.x.read(x_next)
y_traj = [model.y.read(y) for y in ys]

# === 7. 保存 ===
result.save("spring_mass_result.parquet")
```

### 7.2 JAX 后端

```python
import jax
import jax.numpy as jnp

# === 编译 ===
model = fr.Compiler(backend="jax").compile(builder)

# === JIT ===
continuous_fn_jit = jax.jit(model.continuous_fn)

# === 运行 ===
xdot, y, effects = continuous_fn_jit(0.0, x0, u0, p0)

# === 梯度 ===
# 计算 xdot 对 x 的 Jacobian
jac_fn = jax.jacfwd(lambda x: continuous_fn_jit(0.0, x, u0, p0)[0])
A = jac_fn(x0)
```

### 7.3 CasADi 后端

```python
# === 编译 ===
model = fr.Compiler(backend="casadi").compile(builder)

# === 获取符号函数 ===
# CasADi 后端生成的是 MX 符号函数
# 可以直接用于 Opti（优化）

import casadi as ca

opti = ca.Opti()
x_var = opti.variable(model.n_x)
u_var = opti.variable(model.n_u)

xdot = model.continuous_fn(0.0, x_var, u_var, p0)

# 定义约束
opti.subject_to(xdot == 0)  # 平衡点

# 求解
opti.solver("ipopt")
sol = opti.solve()
```

---

## 8. 与现有 API 的差异

| 现有 API | 理想 API | 变化 |
|---------|---------|------|
| `CompiledModel` | `GeneratedModel` | 更名，反映 CodeGen 模式 |
| `model.continuous_fn(t, x, u, p)` | `model.continuous_fn(t, x, xd, u, p)` | 新增 xd 参数 |
| `model.build_x(symbols)` | `model.x.build(**kwargs)` | 更语义化 |
| `model.get_x(x_flat)` | `model.x.parse(x_flat)` | 更名 |
| `model.x` (VariableSpace) | `model.x` (VariableSpace) | 保留，但数据来源是编译报告 |
| `model._plan` | `model.report` | 更名，更公开 |
| `fr.Integrator` / `IntegratorType` | `ButcherTableau` / `get_tableau`（codegen 内联） | 不再有运行时积分器类，codegen 展开 |
| `Recorder` | `SimulationResult` | 更名，更语义化 |
| `model.discrete_fn(...)` | `model.discrete_fn(t, x, xd, u, p)` → `(x_next, xd_next, y, effects)` | 返回单步积分结果 |
