# FlyRuler 编译器与后端设计文档

> 版本：v1.0  
> 核心设计：**Rust 做分析，Python 做执行，CodeGen 做桥接**

---

## 目录

1. [设计哲学](#1-设计哲学)
2. [编译管线总览](#2-编译管线总览)
3. [Rust 编译器职责](#3-rust-编译器职责)
4. [编译产物（Compilation Report）](#4-编译产物compilation-report)
5. [CodeGen 后端](#5-codegen-后端)
6. [Resource 在 CodeGen 中的处理](#6-resource-在-codegen-中的处理)
7. [Param 的处理策略](#7-param-的处理策略)
8. [代码生成示例](#8-代码生成示例)
9. [后端接口规范](#9-后端接口规范)
10. [与现有 eval 模式的对比](#10-与现有-eval-模式的对比)
11. [生成代码文件导出](#11-生成代码文件导出)

---

## 1. 设计哲学

### 1.1 Rust 做分析，Python 做执行

```
Rust 编译器（分析器）
  ├── IR 验证（类型检查、维度检查、连接检查）
  ├── 拓扑分析（路由、布局、调度）
  └── 生成编译报告（纯元数据，不含数据内容）
        │
        ▼
CodeGen（Python 代码生成器）
  ├── 读取编译报告
  ├── 读取 Python 侧的 resource/param 数据
  └── 生成 backend-specific 的 Python 代码文件
        │
        ▼
运行时（用户代码）
  ├── 导入生成的代码模块
  ├── 通过语义化接口操作向量
  └── 调用生成的函数执行仿真
```

### 1.2 为什么不做 eval 模式

现有 eval 模式的缺陷：

1. **性能**：每步都遍历表达式树、查字典、反射调用 backend 方法 → 开销大
2. **可优化性**：JAX 需要静态图（jit），eval 模式是动态图，无法利用 XLA
3. **可调试性**：用户看不到生成的代码，调试困难
4. **CasADi 不友好**：CasADi 的 MX/SX 需要静态构建计算图，eval 模式每次重建

CodeGen 模式的优势：

1. **性能**：生成的代码是纯 Python 函数，无运行时解释开销
2. **可优化**：JAX 可以 `jax.jit` 整个生成的函数；CasADi 可以一次构建 MX 图
3. **可调试**：用户可以查看生成的 `.py` 文件，理解计算逻辑
4. **可移植**：生成的代码可以独立运行，不依赖 FlyRuler 运行时

### 1.3 前端框架编译到 JS 的类比

```
React/Vue/Svelte 源码
    │
    ├──→ 编译器分析（AST 解析、依赖分析、优化）
    │
    ▼
编译产物（JS 代码 + 元数据映射）
    │
    ├──→ 浏览器执行 JS
    └──→ Source Map 用于调试（映射回源码）

FlyRuler 模型源码（@fr.block / @fr.system）
    │
    ├──→ Rust 编译器分析（拓扑、路由、调度、布局）
    │
    ▼
编译产物（Python 代码 + 编译报告）
    │
    ├──→ Python 运行时执行（NumPy/CasADi/JAX）
    └──→ 编译报告用于语义化接口（映射回端口名）
```

---

## 2. 编译管线总览

```
@fr.system 模型源码
    │
    ├──→ PyIrBuilder（Rust 侧 SystemIr）
    │
    ▼
Rust 编译器 7 步管道
    │
    ├─[1] validate() ──→ Vec<Diagnostic>
    │     └─ Error → 短路返回
    │
    ├─[2] materialize() ──→ Topology + signal_to_port + param_defaults
    ├─[3] RoutingTable::from_topology() ──→ 代理链解析
    ├─[4] VectorLayout::from_topology() ──→ 扁平向量布局
    ├─[5] ExecutionSchedule::from_topology() ──→ 拓扑排序（SCC）
    ├─[6] ExecutionPlan::from_analysis() ──→ BlockContext[] + SlicePlan[]
    │
    └─[7] CompilationReport { ... } ──→ 最终编译产物
              │
              ├──→ CodeGen 读取报告 + ExprNode 树
              │       └── 生成 Python 代码文件
              │
              └──→ 运行时读取报告
                      └── 提供语义化接口（build_x / get_x / ...）
```

### 2.1 编译产物结构

```python
@dataclass
class CompilationReport:
    """Rust 编译器生成的纯元数据报告。"""

    # 基本信息
    name: str                           # 系统名
    diagnostics: list[Diagnostic]       # 编译诊断信息

    # 维度信息
    dimensions: Dimensions              # 各信号类型的总维度
    # {
    #   x: 12,      # 连续状态总维度
    #   xdot: 12,   # 切空间总维度
    #   xd: 4,      # 离散状态总维度
    #   p: 8,       # 参数总维度
    #   u: 6,       # 输入总维度
    #   y: 10,      # 输出总维度
    # }

    # 向量布局（SlicePlan）
    x_plan: SlicePlan                   # 连续状态 → 扁平向量的映射
    xdot_plan: SlicePlan                # 切空间 → 扁平向量的映射
    xd_plan: SlicePlan                  # 离散状态 → 扁平向量的映射
    p_plan: SlicePlan                   # 参数 → 扁平向量的映射
    u_plan: SlicePlan                   # 输入 → 扁平向量的映射
    y_plan: SlicePlan                   # 输出 → 扁平向量的映射
    effect_plan: SlicePlan              # effects → 扁平向量的映射

    # 变量空间布局（VariableSpacePlan）
    # 包含更丰富的元数据：端口名、维度、流形、单位、描述等
    x_space: VariableSpacePlan
    xdot_space: VariableSpacePlan
    xd_space: VariableSpacePlan
    p_space: VariableSpacePlan
    u_space: VariableSpacePlan
    y_space: VariableSpacePlan

    # 流形 segment（同时描述 storage representation 与 tangent layout）
    manifold_segments_plan: list[ManifoldSegment]

    # 执行调度
    execution_order: list[str]          # Block 执行顺序（path-keyed）
    schedule: ExecutionSchedule         # SCC 信息、Phase 1/2 分组

    # Block 程序（path → BlockProgram）
    block_programs: dict[str, BlockProgram]
    # BlockProgram {
    #   path: str,
    #   state_outputs: dict[str, ExprNode],   # Phase 1 输出（state-dependent）
    #   input_outputs: dict[str, ExprNode],    # Phase 2 输出（input-dependent）
    #   dynamics: dict[str, ExprNode],         # dx/dt = ...
    #   next_step: dict[str, ExprNode],        # x[k+1] = ...
    #   constraints: dict[str, ExprNode],      # 约束
    #   effects: dict[str, ExprNode],          # effects
    # }

    # 连接信息
    connections: list[Connection]       # src_path → dst_path

    # Param 默认值
    param_defaults: dict[str, Any]      # 路径 → 默认值

    # Resource 声明（元数据，不含数据内容）
    resources: dict[str, ResourceMeta]  # 路径 → {name, kind, shape, dtype}

    # 系统输入/输出
    system_inputs: list[PortMeta]       # 根输入端口元数据
    system_outputs: list[PortMeta]      # 根输出端口元数据
```

---

## 3. Rust 编译器职责

Rust 编译器只做**分析**，不做**执行**。它不接触任何 Python 值、resource 数据、param 值。

### 3.1 Rust 编译器需要的信息

| 信息                                         | 来源          | Rust 是否接收               |
| -------------------------------------------- | ------------- | --------------------------- |
| Block 端口声明（name, dim, dtype, manifold） | PyIrBuilder   | ✅                           |
| Block 表达式树（ExprNode）                   | PyIrBuilder   | ✅（纯结构，不含数据）       |
| System 连接关系                              | PyIrBuilder   | ✅                           |
| Resource 元数据（name, kind, shape, dtype）  | PyIrBuilder   | ✅                           |
| Resource 实际数据（grid_points, values）     | Python 用户   | ❌（Rust 不需要）            |
| Param 默认值（标量/list）                    | PyIrBuilder   | ✅（小量数据，用于常量折叠） |
| Param 运行时值                               | Python 运行时 | ❌                           |

### 3.2 Rust 编译器不做什么

1. **不序列化 resource 数据** —— grid_points/values 等大数组留在 Python 侧
2. **不执行表达式** —— 表达式树留在编译产物中，由 CodeGen 处理
3. **不涉及 backend 选择** —— backend 是 CodeGen 和运行时的决定
4. **不生成可执行代码** —— 只生成元数据报告

---

## 4. 编译产物（Compilation Report）

### 4.1 设计原则

编译产物是纯 Python 对象（dataclass），可以被：
- CodeGen 读取 → 生成代码文件
- 运行时读取 → 提供语义化接口
- 序列化 → 保存到磁盘，下次直接加载（无需重新编译）

### 4.2 BlockProgram 中的表达式

```python
@dataclass
class BlockProgram:
    """单个 Block 的计算程序。"""
    path: str

    # Phase 1: state-dependent outputs（无外部依赖，可并行）
    state_outputs: dict[str, ExprNode]

    # Phase 2: input-dependent outputs（依赖上游 output）
    input_outputs: dict[str, ExprNode]

    # 动力学方程
    dynamics: dict[str, ExprNode]      # key: state_local_name, value: rhs_expr

    # 离散更新
    next_step: dict[str, ExprNode]     # key: dstate_local_name, value: next_expr

    # 约束
    constraints: dict[str, ExprNode]   # key: state_local_name, value: constraint_expr

    # Effects
    effects: dict[str, ExprNode]
```

ExprNode 是树结构，CodeGen 通过遍历树生成代码。

### 4.3 ExprNode 的序列化

ExprNode 需要被序列化到编译产物中。当前已实现 serde 序列化（JSON）。

但 CodeGen 在 Python 侧读取时，需要解析这些 JSON。可以：
- 方案 A：编译产物中直接包含 Python 可见的 PyExprNode 对象（当前已实现）
- 方案 B：将 BlockProgram 序列化为 JSON，CodeGen 在 Python 侧解析

当前已实现方案 A（PyO3 暴露 PyExprNode），可以直接使用。

---

## 5. CodeGen 后端

### 5.1 职责

CodeGen 是 Python 侧模块，职责：
1. 读取 CompilationReport
2. 遍历 BlockProgram 中的 ExprNode 树
3. 生成 backend-specific 的 Python 代码文件
4. 处理 resource 引用（通过路径查找实际数据）
5. 处理 param 默认值（编译期常量折叠）

### 5.2 生成的代码结构

生成的 Python 代码（由 Jinja2 模板 + StructuralCodeGen emitter 产生）包含：

```python
# 文件: generated_f16.py
# 自动生成，请勿手动修改

import numpy as np
from fly_ruler_runtime import load_resource  # 运行时资源加载

# === Resource 数据（运行时加载）===
_RESOURCE_REGISTRY = {}

def _init_resources():
    """初始化 resource 数据。在模块导入时或首次调用时执行。"""
    _RESOURCE_REGISTRY["Root.aero::cl"] = load_resource("Root.aero::cl")
    _RESOURCE_REGISTRY["Root.aero::cd"] = load_resource("Root.aero::cd")
    # ...

# === Param 默认值（编译期常量）===
_PARAM_DEFAULTS = {
    "Root.plant::m": 1000.0,
    "Root.plant::k": 10.0,
    "Root.controller::kp": 2.0,
    # ...
}

# === Block: Root.plant ===
def _block_plant__phase1(x, p):
    """Phase 1: state-dependent outputs."""
    # state_outputs
    x_local = x["Root.plant::x"]  # 或从扁平向量 slice
    # ...
    y1 = x_local + 1.0
    return {"y1": y1}

def _block_plant__phase2(x, p, u):
    """Phase 2: input-dependent outputs + dynamics."""
    # input_outputs
    u_local = u["Root.plant::u"]
    # ...
    y2 = u_local * 2.0

    # dynamics
    x_dot = ...

    return {"y2": y2, "x_dot": x_dot}

# === Block: Root.controller ===
def _block_controller__phase1(x, p):
    """..."""
    ...

# === Block: Root._expr_1 (auto_expr_block) ===
def _block__expr_1__phase2(x, p, u):
    """自动生成的 Expr Block."""
    in0 = u["Root._expr_1::in0"]
    in1 = u["Root._expr_1::in1"]
    return {"out": in0 + in1}

# === 系统级连续函数 ===
def continuous_fn(t, x_flat, u_flat, p_flat):
    """
    系统级连续动力学函数。

    Parameters
    ----------
    t : float
        当前时间
    x_flat : ndarray
        连续状态扁平向量，shape=(n_x,)
    u_flat : ndarray
        输入扁平向量，shape=(n_u,)
    p_flat : ndarray
        参数扁平向量，shape=(n_p,)

    Returns
    -------
    xdot_flat : ndarray
        状态导数扁平向量，shape=(n_xdot,)
    y_flat : ndarray
        输出扁平向量，shape=(n_y,)
    effects_flat : ndarray
        effects 扁平向量，shape=(n_effects,)
    """
    # 1. 解包扁平向量到局部变量（根据 layout）
    x = _unpack_x(x_flat)
    u = _unpack_u(u_flat)
    p = _unpack_p(p_flat)

    # 2. Phase 1: 计算所有 state-dependent outputs（无依赖，可并行）
    y_state = {}
    y_state.update(_block_plant__phase1(x, p))
    y_state.update(_block_controller__phase1(x, p))
    # ...

    # 3. Phase 2: 按拓扑序计算 input-dependent outputs
    y_input = {}
    # 按 execution_order 调度
    y_input.update(_block_plant__phase2(x, p, u))
    y_input.update(_block__expr_1__phase2(x, p, u))
    y_input.update(_block_controller__phase2(x, p, u))
    # ...

    # 4. 合并输出
    y_all = {**y_state, **y_input}

    # 5. 收集 dynamics
    xdot = _collect_dynamics(y_all)

    # 6. 收集 effects
    effects = _collect_effects(y_all)

    # 7. 打包扁平向量
    xdot_flat = _pack_xdot(xdot)
    y_flat = np.concatenate([np.asarray(y_all[path]).reshape(-1) for path in output_routes])
    effects_flat = _pack_effects(effects)

    return xdot_flat, y_flat, effects_flat

# === 系统级离散函数（单步 Butcher tableau 积分器，Jinja2 模板生成）===
# 源码在 codegen/templates/discrete_fn.jinja2（或 discrete_fn_scan.jinja2 for JAX）
def discrete_fn(t0, x0_flat, xd0_flat, u_flat, p_flat, resource_data=None):
    """Single-step simulation with inlined Butcher tableau integrator.
    Returns (x_next, xd_next, y, effects).
    """
    x, xd = x0_flat, xd0_flat
    t_step = t0

    # --- Inlined stages from Butcher tableau ---
    # Stage 0 (c=0): k0 = continuous_fn(...)
    # Stage 1 (c=0.5): k1 = continuous_fn(t + 0.5*dt, x + 0.5*dt*k0, ...)
    # ... additional stages depending on tableau ...
    # RKMK: SO3 states use representation-specific right composition instead of x + dt*k

    # Assembly: x_next = x + dt * sum(b_j * k_j)
    x_next = constrain_fn(t_step + _DT, x_next, xd, u_flat, p_flat, ...)
    _, xd_next, y, effects = continuous_fn(t_step + _DT, x_next, xd, ...)
    return x_next, xd_next, y, effects
def constrain_fn(x_flat, p_flat):
    """..."""
    ...

# === 辅助函数：解包/打包 ===
def _unpack_x(x_flat):
    """将扁平向量解包为 dict[path, value]."""
    return {
        "Root.plant::x": x_flat[0:3],
        "Root.plant::v": x_flat[3:6],
        "Root.controller::integral": x_flat[6:9],
        # ...
    }

def _pack_xdot(xdot):
    """将 dict 打包为扁平向量。"""
    out = np.empty(9)
    out[0:3] = xdot["Root.plant::x"]
    out[3:6] = xdot["Root.plant::v"]
    out[6:9] = xdot["Root.controller::integral"]
    return out

# ... 其他 unpack/pack 函数
```

### 5.3 生成代码的特点

1. **纯函数**：无状态，输入输出都是 numpy array（或 CasADi MX / JAX array）
2. **扁平向量接口**：输入输出都是一维向量，便于外部调用和并行化
3. **路径硬编码**：端口路径在生成代码中是字符串常量，调试时可读
4. **Resource 延迟加载**：resource 数据不在生成代码中，运行时通过 `_init_resources()` 加载
5. **Param 常量折叠**：param 默认值在编译期已知，直接内联到代码中

### 5.4 不同 backend 的代码差异

**NumPy 后端**：
```python
def continuous_fn(t, x_flat, u_flat, p_flat):
    # 直接使用 numpy 运算
    y = np.sin(x) + u
    return xdot_flat, y_flat, effects_flat
```

**CasADi 后端**：
```python
def continuous_fn(t, x_flat, u_flat, p_flat):
    # 使用 CasADi 的 MX/SX 类型
    # 注意：CasADi 不支持索引赋值，需要用 vertcat/horzcat
    xdot = ca.vertcat(xdot1, xdot2, xdot3)
    return xdot, y_flat, effects_flat
```

backend 别名前缀（``np``/``ca``/``jnp``）。模板文件位于 `codegen/templates/`。

**JAX 后端**：
```python
def continuous_fn(t, x_flat, u_flat, p_flat):
    # 纯函数，无副作用，可被 jax.jit
    y = jnp.sin(x) + u
    return xdot_flat, y_flat, effects_flat

# discrete_fn 使用单步函数 优化循环（discrete_fn_scan.jinja2）
# 用户可以在外部做：
# continuous_fn_jit = jax.jit(continuous_fn)
```

---

## 6. Resource 在 CodeGen 中的处理

### 6.1 核心原则

**Resource 数据不进入 Rust，不进入编译产物，只在 CodeGen 和运行时使用。**

### 6.2 建模期的 Resource 声明

```python
@fr.block
def AeroLookup():
    alpha = fr.input("alpha", 1)

    cl_table = fr.resource.interpolator(
        name="cl",
        grid_points=[np.linspace(-10, 30, 41)],  # 大数组，留在 Python
        values=cl_data,                            # 大数组，留在 Python
    )

    fr.output("cl", cl_table(alpha))
```

### 6.3 Rust 编译器看到的 Resource

Rust 只收到元数据：
```json
{
  "resources": {
    "Root.AeroLookup::cl": {
      "name": "cl",
      "kind": "interpolator",
      "shape": [41],
      "dtype": "Float",
      "input_dims": [1],
      "output_dim": 1
    }
  }
}
```

### 6.4 CodeGen 生成的 Resource 代码

```python
# 在生成的代码中，resource 作为外部引用
_RESOURCE_REGISTRY = {}

def _init_resources(resource_provider):
    """
    从 resource_provider 加载 resource 数据。

    Parameters
    ----------
    resource_provider : callable
        接受 resource_path (str) -> 返回 resource 数据对象
    """
    _RESOURCE_REGISTRY["Root.AeroLookup::cl"] = resource_provider("Root.AeroLookup::cl")

# Block 中使用 resource
def _block_AeroLookup__phase2(x, p, u):
    alpha = u["Root.AeroLookup::alpha"]
    cl_table = _RESOURCE_REGISTRY["Root.AeroLookup::cl"]
    cl = cl_table(alpha)
    return {"cl": cl}
```

### 6.5 Resource Provider

```python
# fly_ruler_runtime.py

class ResourceProvider:
    """Resource 数据的提供者。"""

    def __init__(self):
        self._data: dict[str, Any] = {}

    def register(self, path: str, data: Any) -> None:
        """注册 resource 数据。"""
        self._data[path] = data

    def __call__(self, path: str) -> Any:
        """通过路径获取 resource 数据。"""
        if path not in self._data:
            raise KeyError(f"Resource not found: {path}")
        return self._data[path]

    def load_from_builder(self, builder: PyIrBuilder) -> None:
        """从 builder 加载所有 resource 声明的数据。"""
        # builder 中保存了 resource 的 Python 侧数据
        for path, res in builder.resources.items():
            self.register(path, res.data)
```

### 6.6 为什么 Rust 不持有 Resource 数据

| 原因     | 说明                                                   |
| -------- | ------------------------------------------------------ |
| 性能     | grid_points + values 可能是 MB 级，JSON 序列化开销极大 |
| 必要性   | Rust 编译器只需要 shape/dtype 做布局，不需要数据值     |
| 灵活性   | 运行时替换 resource 数据不需要重新编译                 |
| 代码生成 | 生成的代码中 resource 是外部引用，与 FlyRuler 解耦     |

---

## 7. Param 的处理策略

### 7.1 Param 的两种使用模式

**模式 A：编译期固定（常量参数）**
```python
@fr.block
def Plant():
    m = fr.param("m", default=1000.0)   # 编译期已知
```
- 默认值在编译期已知
- CodeGen 将默认值**内联**到生成的代码中
- 运行时通过 `p_flat` 传入的值被忽略（或作为覆盖）

**模式 B：运行时可变（动态参数）**
```python
@fr.block
def Plant():
    m = fr.param("m", dim=1)            # 无默认值，运行时传入
```
- 无默认值，必须从 `p_flat` 传入
- 生成的代码从 `p_flat` 中读取 param 值

### 7.2 CodeGen 中的 Param 处理

```python
# 生成的代码中

# 如果 param 有默认值且用户未覆盖
_PARAM_DEFAULTS = {
    "Root.plant::m": 1000.0,
    "Root.plant::k": 10.0,
}

def _get_param(p_flat, path, idx, size):
    """获取参数值：优先从 p_flat，fallback 到默认值。"""
    if p_flat is not None:
        return p_flat[idx:idx+size]
    return _PARAM_DEFAULTS.get(path, 0.0)

def continuous_fn(t, x_flat, u_flat, p_flat=None):
    # 解包参数
    m = _get_param(p_flat, "Root.plant::m", 0, 1)
    k = _get_param(p_flat, "Root.plant::k", 1, 1)
    # ...
```

### 7.3 Rust 编译器中的 Param

Rust 编译器接收 param 默认值（用于常量折叠和布局计算）：
- 如果有默认值 → 用于确定 dim/dtype（如果用户未显式声明）
- 默认值序列化为 JSON（标量或小 list），不接收大数组

如果 param 无默认值：
- 用户必须显式声明 dim
- Rust 编译器只记录 dim/dtype，不记录值

---

## 8. 代码生成示例

### 8.1 完整示例：弹簧质量系统

模型源码：
```python
@fr.block
def SpringMass(m: float = 1.0, k: float = 1.0):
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
    plant = SpringMass(name="plant", m=2.0, k=10.0)
    ref >> plant.f
    fr.export(y=plant.x)
```

生成的代码（NumPy 后端）：
```python
# generated_ClosedLoop.py
import numpy as np

# === Param 默认值 ===
_PARAM_DEFAULTS = {
    "Root.plant::m": 2.0,    # 用户传入的 m=2.0
    "Root.plant::k": 10.0,   # 用户传入的 k=10.0
}

# === 解包函数 ===
def _unpack_x(x_flat):
    return {
        "Root.plant::x": x_flat[0:1],
        "Root.plant::v": x_flat[1:2],
    }

def _unpack_u(u_flat):
    return {
        "Root::ref": u_flat[0:1],
    }

def _unpack_p(p_flat):
    if p_flat is None:
        return _PARAM_DEFAULTS
    return {
        "Root.plant::m": p_flat[0:1],
        "Root.plant::k": p_flat[1:2],
    }

def _pack_xdot(xdot):
    out = np.empty(2)
    out[0:1] = xdot["Root.plant::x"]
    out[1:2] = xdot["Root.plant::v"]
    return out

# === Block: Root.plant ===
def _block_plant__phase1(x, p):
    """State-dependent outputs: x, v"""
    return {
        "Root.plant::x": x["Root.plant::x"],
        "Root.plant::v": x["Root.plant::v"],
    }

def _block_plant__phase2(x, p, u):
    """Input-dependent outputs + dynamics."""
    x_local = x["Root.plant::x"]
    v_local = x["Root.plant::v"]
    f_local = u["Root.plant::f"]
    m_local = p["Root.plant::m"]
    k_local = p["Root.plant::k"]

    # dynamics
    x_dot = v_local
    v_dot = (f_local - k_local * x_local) / m_local

    return {
        "Root.plant::x_dot": x_dot,
        "Root.plant::v_dot": v_dot,
    }

# === 系统级连续函数 ===
def continuous_fn(t, x_flat, u_flat, p_flat=None):
    x = _unpack_x(x_flat)
    u = _unpack_u(u_flat)
    p = _unpack_p(p_flat)

    # Phase 1
    y = {}
    y.update(_block_plant__phase1(x, p))

    # Phase 2
    y.update(_block_plant__phase2(x, p, u))

    # 路由：系统输入 ref → plant.f
    u["Root.plant::f"] = u["Root::ref"]

    # 路由：plant.x → 系统输出 y
    y["Root::y"] = y["Root.plant::x"]

    # Collect dynamics
    xdot = _pack_xdot({
        "Root.plant::x": y["Root.plant::x_dot"],
        "Root.plant::v": y["Root.plant::v_dot"],
    })

    # Collect outputs
    y_flat = np.asarray(y["Root::y"]).reshape(-1)

    return xdot, y_flat

# === 约束函数 ===
def constrain_fn(x_flat, p_flat=None):
    # 本系统无约束
    return x_flat
```

### 8.2 JAX 后端的差异

```python
# generated_ClosedLoop_jax.py
import jax.numpy as jnp

# 与 NumPy 版本结构相同，但使用 jnp 替代 np
# 函数可被 jax.jit

def continuous_fn(t, x_flat, u_flat, p_flat=None):
    x = _unpack_x(x_flat)
    u = _unpack_u(u_flat)
    p = _unpack_p(p_flat)

    # ... 与 NumPy 版本逻辑相同，但使用 jnp ...

    return xdot, y_flat

# 用户代码：
# fn = jax.jit(continuous_fn)
# xdot, y = fn(t, x, u, p)
```

---

## 9. 后端接口规范

### 9.1 CodeGen 接口

```python
class CodeGenBackend(ABC):
    """代码生成后端基类。"""

    @property
    @abstractmethod
    def name(self) -> str:
        """后端名称，如 'numpy', 'casadi', 'jax'."""

    @abstractmethod
    def generate(
        self,
        report: CompilationReport,
        output_path: str,
        resource_provider: ResourceProvider,
    ) -> GeneratedModule:
        """
        生成代码文件。

        Parameters
        ----------
        report : CompilationReport
            Rust 编译器生成的编译报告
        output_path : str
            输出文件路径
        resource_provider : ResourceProvider
            Resource 数据提供者

        Returns
        -------
        GeneratedModule
            生成的模块信息，包含 continuous_fn, discrete_fn, constrain_fn 等
        """

    @abstractmethod
    def lower_expr(self, node: ExprNode, env: dict[str, str]) -> str:
        """
        将 ExprNode 下转为目标语言的代码字符串。

        Parameters
        ----------
        node : ExprNode
            表达式节点
        env : dict[str, str]
            信号路径 → 局部变量名的映射

        Returns
        -------
        str
            代码字符串，如 "np.sin(x) + y"
        """
```

### 9.2 生成的模块接口

```python
@dataclass
class GeneratedModule:
    """代码生成产物。"""

    # 生成的函数
    continuous_fn: Callable              # (t, x_flat, u_flat, p_flat) -> (xdot_flat, y_flat, effects_flat)
    discrete_fn: Callable                # (t0, x0_flat, xd0_flat, u_flat, p_flat, steps) -> (x_next, xd_next, y, effects)
    constrain_fn: Callable               # (x_flat, p_flat) -> x_constrained_flat

    # 元数据
    report: CompilationReport            # 原始编译报告
    source_code: str                     # 生成的源代码（用于调试）
    source_path: str | None              # 源代码文件路径

    # 维度信息
    n_x: int                             # 连续状态维度
    n_xdot: int                          # 切空间维度
    n_xd: int                            # 离散状态维度
    n_p: int                             # 参数维度
    n_u: int                             # 输入维度
    n_y: int                             # 输出维度
```

### 9.3 编译器接口

```python
@dataclass
class CompilerSpec:
    """编译规格 — 单字段控制 codegen + runtime backend。"""
    backend: str = "numpy"            # "numpy" / "casadi" / "jax"
    integrator: str | None = None     # "euler" / "rk4" / … (默认 "euler")
    so3_integrator: SO3Integrator = "rkmk"      # "rkmk" / "projected"
    dt: float = 0.01
    output_dir: str | None = None     # 可选：导出生成源码到文件系统

class Compiler(Generic[Symbol]):
    """将 PyIrBuilder 编译为 CompiledModel。"""

    def __init__(self, spec: CompilerSpec | None = None):
        self.spec = spec or CompilerSpec()

    def compile(
        self,
        source: PyIrBuilder,
        backend: type | None = None,  # 可选覆盖 runtime backend
    ) -> CompiledModel:
        """编译 source 为 CompiledModel。
        
        backend 若为 None 则从 CompilerSpec.backend 自动解析。
        """
        plan = PyCompiler.compile_from_builder(source)

        # 收集 resource 数据
        resource_map = {path: self._get_resource_data(path) 
                        for path in source.resource_paths}

        codegen = self._get_codegen_backend()  # 从 spec.backend 解析
        module = codegen.generate(
            plan, resource_map=resource_map,
            dt=self.spec.dt, integrator=self.spec.integrator or "euler",
            so3_integrator=self.spec.so3_integrator,
            output_dir=self.spec.output_dir,
        )

        runtime_backend = backend if backend is not None \
                          else self._get_runtime_backend()
        return CompiledModel(
            module=module, plan=plan,
            backend=runtime_backend, dt=self.spec.dt,
        )
```

### 9.4 GeneratedModel（运行时接口）

```python
class GeneratedModel:
    """
    生成的模型。

    提供：
    1. 底层函数（continuous_fn / discrete_fn / constrain_fn）
    2. 语义化接口（build_x / get_x / ...）
    """
    def discrete_fn(self):
        return self._module.discrete_fn

    @property
    def constrain_fn(self):
        return self._module.constrain_fn

    # === 语义化接口：构建扁平向量 ===
    def build_x(self, **kwargs: np.ndarray) -> np.ndarray:
        """从端口名构建连续状态扁平向量。"""
        return self._report.x_space.build(**kwargs)

    def build_u(self, **kwargs: np.ndarray) -> np.ndarray:
        """从端口名构建输入扁平向量。"""
        return self._report.u_space.build(**kwargs)

    def build_p(self, **kwargs: np.ndarray) -> np.ndarray:
        """从端口名构建参数扁平向量。"""
        return self._report.p_space.build(**kwargs)

    # === 语义化接口：解析扁平向量 ===
    def get_x(self, x_flat: np.ndarray) -> dict[str, np.ndarray]:
        """从连续状态扁平向量解析端口值。"""
        return self._report.x_space.parse(x_flat)

    def get_y(self, y_flat: np.ndarray) -> dict[str, np.ndarray]:
        """从输出扁平向量解析端口值。"""
        return self._report.y_space.parse(y_flat)

    def get_xdot(self, xdot_flat: np.ndarray) -> dict[str, np.ndarray]:
        """从切空间扁平向量解析端口值。"""
        return self._report.xdot_space.parse(xdot_flat)
```

---

## 10. 与现有 eval 模式的对比

eval 模式已完全移除（Phase J，2026-06-06）。当前只有 CodeGen 模式。

### 10.1 迁移路径（已完成）

- Phase 1：并行支持两种模式 ✅
- Phase 2：CodeGen 成为默认 ✅
- Phase 3：移除 eval 模式 ✅（Phase J，2026-06-06）

---

## 附录：术语表

| 术语                   | 含义                                                   |
| ---------------------- | ------------------------------------------------------ |
| **CompilationReport**  | Rust 编译器生成的纯元数据报告，不含数据内容            |
| **BlockProgram**       | 单个 Block 的计算程序，包含 ExprNode 树                |
| **CodeGen**            | 代码生成器，将编译报告 + ExprNode 转为 Python 代码     |
| **GeneratedModule**    | CodeGen 的产物，包含 continuous_fn 等函数              |
| **GeneratedModel**     | 运行时包装对象，包含底层函数 + 语义化接口              |
| **ResourceProvider**   | Resource 数据的提供者，通过路径返回数据                |
| **SlicePlan**          | 扁平向量 ↔ 结构化信号的映射计划                        |
| **VariableSpacePlan**  | 包含丰富元数据的变量空间计划（含名称、维度、流形等）   |
| **Flat Vector**        | 连续的一维数组，所有信号按 SlicePlan 排列              |
| **Semantic Interface** | 通过端口名（字符串）操作信号的接口，如 build_x / get_x |

---

## 11. 生成代码文件导出

### 11.1 概述

CodeGen 支持可选的 `output_dir` 参数，将生成的 Python 源码写入文件系统，方便用户直接阅读和调试生成的代码。

### 11.2 使用方式

**CompilerSpec 配置：**

```python
from fly_ruler_core import Compiler, CompilerSpec

spec = CompilerSpec(
    backend="numpy",      # 同时决定 codegen + runtime backend
    integrator="rk4",
    so3_integrator="rkmk",  # 默认；可选 "projected" 做 representation-specific projection
    dt=0.01,
    output_dir="./generated",  # 输出目录
)
compiler = Compiler(spec)
model = compiler.compile(my_system())
# 源码将写入 ./generated/<system_name>_numpy_flyruler.py
```

**直接使用 CodeGen backend：**

```python
from fly_ruler_core.codegen import NumPyCodeGen

gen = NumPyCodeGen()
source = gen.generate_source(plan, output_dir="./generated")
# 源码将写入 ./generated/<plan_name>_numpy_flyruler.py
```

### 11.3 文件命名规则

生成的文件命名格式为 `<plan_name>_<backend>_flyruler.py`：
- `plan_name`: 系统名称（如 `MySystem`）
- `backend`: CodeGen 后端名称（`numpy` / `casadi` / `jax`）

### 11.4 生成文件内容

生成的 `.py` 文件是完整的、自包含的 Python 模块，包含：
- Backend import（`import numpy as np` / `import casadi as ca` / `import jax.numpy as jnp`）
- 维度常量（`_N_X`, `_N_U`, `_N_Y` 等）
- 参数默认值（`_PARAM_DEFAULTS`）
- 资源初始化（`_init_resources`）
- 必要的 Unpack/Pack 辅助函数（如 `_unpack_x`、`_pack_xdot`）；系统输出根据已编译 routing 直接组装，不生成未使用的 `_pack_y`
- Block 级函数（`_block_<name>__phase1`, `_block_<name>__phase2`）
- 系统级函数（`continuous_fn`, `discrete_fn`, `constrain_fn`）
- 当前 SO3 积分策略实际需要的辅助函数（如有 SO3 状态）

用户可以直接 `import` 或阅读生成的文件来理解编译器的输出。
