# 编译器

`Compiler` 是连接建模与分析管线到运行时的桥梁。它接收 `System`，利用分析管线产生 `CompiledModel`。

## `CompilerSpec`

```python
from fly_ruler_core import Compiler, CompilerSpec
from fly_ruler_std.integrator import RK4Integrator

spec = CompilerSpec(
    integrator_cls=RK4Integrator,  # 积分器类型
    dt=0.01,                       # 时间步长 (s)
)
model = Compiler(spec).compile(system)
```

`CompilerSpec` 当前支持的字段：

| 字段             | 类型  | 说明                                                                                                                                                                        |
| ---------------- | ----- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `integrator_cls` | Type  | 积分器类（`EulerIntegrator`、`MidpointIntegrator`、`HeunIntegrator`、`BogackiShampineIntegrator`、`RK4Integrator`、`DormandPrince5Integrator`、`DormandPrince8Integrator`） |
| `dt`             | float | 仿真步长                                                                                                                                                                    |

## 编译流程

```
System (Python)
    ↓
PyTopology (Rust FFI)
    ↓
分析管线 (Routing → Layout → Schedule)
    ↓
ExecutionPlan
    ↓
模板实例化（integrator + block code）
    ↓
CompiledModel (Python)
```

## `CompiledModel`

编译后返回的核心对象，提供仿真所需的全部接口。

### 关键属性

| 属性                                      | 类型             | 说明              |
| ----------------------------------------- | ---------------- | ----------------- |
| `backend`                                 | `MathBackend`    | 数学后端类型      |
| `dt`                                      | float            | 时间步长          |
| `x_keys` / `xdot_keys` / `xd_keys` / `u_keys` / `y_keys` / `p_keys` / `probe_keys` | `list[str]` | 各扁平向量的键列表 |
| `layout`                                  | `VectorLayout`   | 向量布局          |
| `execution_plan`                          | `ExecutionPlan`  | 执行计划          |
| `param_defaults`                          | `dict[str, Any]` | 参数路径 → 默认值 |

### 关键方法

```python
# 向量构建
x = model.build_x({port.path: value})
u = model.build_u({port.path: value})
p = model.build_p({port.path: value})   # 缺失参数用 Block 声明的 default 或 0
xd = model.build_xd()

# 向量解构
x_map = model.get_x(x)  # → {port.path: ndarray}
y_map = model.get_y(y)

# 离散时间步进
x, xd, y, mon = model.discrete_fn(t, x, xd, u, p)

# 连续时间速度（用于 Trim/Linearize）
x_dot, xd_next, y, mon = model.continuous_fn(t, x, xd, u, p)

# 序列化
model.dump()  # → dict (用于 Recorder metadata)
```

`build_p` 的默认值机制：编译阶段通过 `execution_plan.contexts` 遍历每个 Block 的参数切片，收集 `BlockDefinition` 中声明的 `default`。这些默认值保存在 `CompiledModel.param_defaults` 中，构建参数向量时按路径自动填充，不影响 Rust 侧的拓扑、布局或调度。

## `discrete_fn` 签名

```python
def discrete_fn(t, x, xd, u, p) -> tuple[x, xd, y, monitor]:
    """
    执行一个离散时间步。

    参数:
        t:    当前时间 (scalar)
        x:    连续状态 (flat vector)
        xd:   离散状态 (flat vector)
        u:    输入    (flat vector)
        p:    参数    (flat vector)

    返回:
        (x_next, xd_next, y, monitor)
    """
```

`discrete_fn` 内部将 `continuous_fn` 适配为紧凑向量场 `ode_fn(t, x)` 传入积分器；积分器完成状态推进后，再施加 `constrain_fn` 约束，并再次调用 `continuous_fn` 获取当前步的输出与监测值。两阶段执行（Phase 1 state-dependent 输出透传 + Phase 2 input-dependent 输出计算、导数与离散更新）发生在 `continuous_fn` 内部，而非积分器中。

## `continuous_fn` 签名

```python
def continuous_fn(t, x, xd, u, p) -> tuple[x_dot, xd_next, y, monitor]:
    """仅计算连续速度，不推进状态。供 TrimSolver / LinearizationSolver 使用。"""
```

`x_dot` 使用 `layout.continuous_tangents` 解读：Euclidean 状态的速度维度与状态相同；`SO3` 状态以 4 维 unit quaternion 存储，但速度是 3 维角速度。`layout.manifold_indices_plan` 提供每种流形类型的 `(state_start, state_end, tangent_start, tangent_end)` 索引，供积分器在 step 内做几何积分。

## 相关页面

- [分析管线](/dev/core/analysis)
- [积分器与流形状态](/dev/std/integrator)
- [用户端使用](/guide/system-building)
