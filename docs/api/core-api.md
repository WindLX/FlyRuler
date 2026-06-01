# Core Python API

`fly_ruler_core` 的 Python 公开接口。

## `fly_ruler_core.compiler`

### `Compiler`

```python
class Compiler:
    def __init__(self, spec: CompilerSpec)
    def compile(self, *, system: System) -> CompiledModel
```

### `CompilerSpec`

```python
@dataclass
class CompilerSpec:
    integrator_cls: Type  # 积分器类
    dt: float             # 时间步长
```

### `CompiledModel`

```python
@dataclass
class CompiledModel(Generic[Symbol]):
    # ── 可执行函数 ──
    continuous_fn: StepFnType   # (t, x, xd, u, p) -> (x_dot, xd_next, y, monitor)
    discrete_fn: StepFnType     # (t, x, xd, u, p) -> (x_next, xd_next, y, monitor)
    constrain_fn: Callable      # (t, x, xd, u, p) -> x_constrained

    # ── 分析结果 ──
    routing: PyRoutingTable         # 路由表（端口连接解析结果）
    layout: PyVectorLayout          # 向量布局（信号→偏移映射）
    execution_plan: PyExecutionPlan # 执行计划（Block 级切片计划）
    probe_layout: PyProbeMapping    # 探针布局（动态发现）
    execution_order: list[BlockId]  # Block 拓扑排序执行顺序
    block_map: dict[BlockId, Block] # BlockId → Block 实例映射
    system: System                  # 原始 System 引用

    # ── 参数与配置 ──
    param_defaults: dict[str, Any]  # 参数路径 → 默认值
    dt: float                       # 时间步长
    backend: type                   # 数学后端类型

    # ── 顶层变量空间（post_init 构造） ──
    x: VariableSpace                # 连续状态
    xdot: VariableSpace             # 连续状态切空间速度
    xd: VariableSpace               # 离散状态
    u: VariableSpace                # 输入
    p: VariableSpace                # 参数
    y: VariableSpace                # 输出

    # ── 键列表属性 ──
    x_keys: list[str]               # 连续状态变量路径
    xdot_keys: list[str]            # 切空间速度变量路径
    xd_keys: list[str]              # 离散状态变量路径
    u_keys: list[str]               # 输入变量路径
    y_keys: list[str]               # 输出变量路径
    p_keys: list[str]               # 参数变量路径
    probe_keys: list[str]           # 探针变量路径

    # ── 构造方法（推荐用顶层变量空间替代） ──
    def build_x(self, symbols: dict = None, **kwargs) -> Symbol
    def build_xdot(self, symbols: dict = None, **kwargs) -> Symbol
    def build_xd(self, symbols: dict = None, **kwargs) -> Symbol
    def build_u(self, symbols: dict = None, **kwargs) -> Symbol
    def build_p(self, symbols: dict = None, **kwargs) -> Symbol

    # ── 解构方法 ──
    def get_x(self, flat: Symbol) -> SymbolGroup
    def get_xdot(self, flat: Symbol) -> SymbolGroup
    def get_xd(self, flat: Symbol) -> SymbolGroup
    def get_u(self, flat: Symbol) -> SymbolGroup
    def get_p(self, flat: Symbol) -> SymbolGroup
    def get_y(self, flat: Symbol) -> SymbolGroup
    def get_monitor(self, flat: Symbol) -> SymbolGroup

    # ── 序列化 ──
    def dump(self) -> dict
```

推荐使用顶层变量空间构造/读取，替代直接调用 `build_*` / `get_*`：

```python
model.u.build({"control_input": 0.5})
model.p.build({"mass": 10000.0})
model.y.read(y_flat)
```

`model.p.build({})` 或 `build_p({})` 允许传入空字典或部分字典。缺失的参数会按以下优先级填充：
1. `BlockDefinition.declare_param(..., default=...)` 声明的默认值
2. 无默认值时补零向量

这让快速原型和结构检查时可以省略物理参数，例如：

```python
p0 = model.p.build({})  # 使用所有 Block 的默认参数
```

## `fly_ruler_core.core`

### `System`

```python
class System:
    def __init__(self, backend: type, name: str = "System")

    # Block 管理
    def add_block(self, cls, *, name: str, config: BlockConfig) -> Block
    # 匿名 Block — 无需定义 Block 子类即可创建轻量级计算块
    def add_anonymous_block(
        self,
        inputs: dict[str, OutputPort | SystemInputPort | SystemOutputPort],
        outputs: dict[str, dict[str, Any] | OutputSpec],
        compute: Callable[[Symbol, SymbolGroup[Symbol], type[MathBackend[Symbol]]], dict[str, Symbol]],
        name: str | None = None,
    ) -> tuple[tuple[OutputPort, ...], Block[Any, Symbol]]
    # 连接
    def wire(self, *connections: PortConnection)
    def connect(self, src: PortDescriptor, tgt: PortDescriptor)  # 兼容逐条连接
    # 系统端口
    def add_input(self, name: str, dim: tuple, dtype="Float", description="", unit="") -> SystemInputPort
    def add_output(self, name: str, dim: tuple, dtype="Float", description="", unit="") -> SystemOutputPort
    def connect(self, src: PortDescriptor, dst: PortDescriptor)
```

推荐用 `system.wire(src >> dst)` 批量连接，`connect(src, dst)` 仍可用于底层或渐进迁移。

`system.interface.alias(name, port, *ports)` 可为编译后的 `model.u/y/x/xd/p` 提供顶层语义名。

#### `System.add_anonymous_block`

`add_anonymous_block` 用于创建**匿名 Block**——无需显式定义 `Block` 子类，即可 inline 声明轻量级信号变换（切片、拼接、算术、单位换算等）。匿名块在拓扑、路由、调度层面与普通 `Block` 完全等价。

**签名**

```python
def add_anonymous_block(
    self,
    inputs: dict[str, OutputPort | SystemInputPort | SystemOutputPort],
    outputs: dict[str, dict[str, Any] | OutputSpec],
    compute: Callable[[Symbol, SymbolGroup[Symbol], type[MathBackend[Symbol]]], dict[str, Symbol]],
    name: str | None = None,
) -> tuple[tuple[OutputPort, ...], Block[Any, Symbol]]
```

**参数**

| 参数 | 类型 | 说明 |
|------|------|------|
| `inputs` | `dict[str, Port]` | 输入端口名 → 已存在的 Port 对象。维度、数据类型（`dtype`）、单位（`unit`）、描述（`description`）**自动从源端口推断**，不再接受裸 `tuple`。 |
| `outputs` | `dict[str, dict \| OutputSpec]` | 输出端口名 → 输出规格。`dict` 可含键 `dim`（必需）、`dtype`（默认 `"Float"`）、`unit`（默认 `""`）、`description`（默认 `""`）。 |
| `compute` | `Callable` | 计算函数，签名为 `(t, u, backend) -> dict[str, Symbol]`。`t` 为时间符号，`u` 为输入命名空间（通过属性访问各输入，如 `u.sig`），`backend` 为数学后端实例，返回值映射输出名到计算结果。 |
| `name` | `str \| None` | 可选自定义名称。为 `None` 时按 `_anon_0`、`_anon_1` … 自动生成唯一名称。若名称冲突则抛出 `ValueError`。 |

**返回值**

返回二元组：
1. `tuple[OutputPort, ...]` — 匿名块的所有输出端口，可直接用于 `system.wire(...)` 的下游连线。
2. `Block[Any, Symbol]` — 匿名块实例本身，可用于检查 `.name`、`.inputs`、`.outputs` 等元数据。

**自动连线行为**

`add_anonymous_block` 内部已自动调用 `system.wire(port >> blk.inputs[name])` 完成输入连线。用户**只需连接匿名块的输出到下游**，无需重复连接输入。

**完整示例**

```python
# 1. 基础算术：两个信号相加
anon_outputs, anon = system.add_anonymous_block(
    inputs={
        "vel": some_block.outputs.velocity,
        "wind": system.wind_input,      # SystemInputPort
    },
    outputs={
        "airspeed": {
            "dim": (1,),
            "dtype": "Float",
            "unit": "m/s",
            "description": "True airspeed",
        }
    },
    compute=lambda t, u, _: {"airspeed": u.vel + u.wind},
    name="airspeed_computation",
)
system.wire(anon.outputs["airspeed"] >> next_block.inputs["u"])

# 2. 信号切片：将 3 维向量拆分为标量
anon_outputs, anon = system.add_anonymous_block(
    inputs={"vec": vector_block.outputs.y},
    outputs={
        "x": {"dim": (1,), "description": "X component"},
        "y": {"dim": (1,), "description": "Y component"},
        "z": {"dim": (1,), "description": "Z component"},
    },
    compute=lambda t, u, _: {
        "x": u.vec[0:1],
        "y": u.vec[1:2],
        "z": u.vec[2:3],
    },
)
system.wire(
    anon.outputs["x"] >> x_ctrl.inputs["u"],
    anon.outputs["y"] >> y_ctrl.inputs["u"],
    anon.outputs["z"] >> z_ctrl.inputs["u"],
)

# 3. 自动命名与批量创建
anon1_out, anon1 = system.add_anonymous_block(
    inputs={"sig": block_a.outputs.out},
    outputs={"out": {"dim": (1,)}},
    compute=lambda t, u, _: {"out": u.sig * 2},
)
anon2_out, anon2 = system.add_anonymous_block(
    inputs={"sig": block_b.outputs.out},
    outputs={"out": {"dim": (1,)}},
    compute=lambda t, u, _: {"out": u.sig + 1},
)
# anon1.name == "_anon_0", anon2.name == "_anon_1"
```

**与显式 `Block` 子类的对比**

| 特性 | 显式 `Block` 子类 | `add_anonymous_block` |
|------|-------------------|----------------------|
| 适用场景 | 可复用、有状态的复杂模型 | 一次性、无状态的轻量变换 |
| 定义方式 | 类定义 + `define()` + 计算接口 | 内联 `dict` + `lambda` |
| 状态支持 | 可声明 `state`、`discrete_state`、`param` | 仅输入相关输出（`source="input"`） |
| 拓扑等价性 | 完整 `Block` | 完整 `Block`（内部动态生成 `_AnonymousBlock`） |

### `Block`

```python
class Block(Generic[Config, Symbol]):
    backend: type[MathBackend]
    name: str
    config: Config
    # 端口访问（通过 Symbol 属性）
    # block.in_port_name, block.out_port_name, block.x_state_name
```

### `SymbolGroup`

```python
class SymbolGroup:
    """端口集合的命名空间访问"""
    # s.x, s.u, s.y, s.A, s.B, etc.
    # 每个属性返回对应端口的 Symbol
```

### `BlockDefinition`

```python
definition = (
    BlockDefinition()
    .declare_input("u", dim=(1,))
    .declare_output("y", dim=(1,), source="input")
    .declare_state("x", dim=(1,))
    .declare_param("gain", dim=(1,), default=[1.0])   # ← 支持默认值
)
```

`declare_param(..., default=...)` 可为参数提供安全默认值。默认值存在于 Python Block 元数据层，不参与 Rust 拓扑或布局计算；仅在 `CompiledModel.build_p()` 缺失参数时自动填充，没有 `default` 时补 `0`。

### `Block` 计算接口

```python
# Phase 1 — 恢复仅依赖状态的输出
compute_state_dep_outputs(t, x, xd, p) -> SymbolGroup

# Phase 2 — 计算输入相关输出、导数与离散更新
compute_input_dep_outputs(t, x, xd, u, p) -> SymbolGroup
compute_derivatives(t, x, xd, u, p) -> SymbolGroup
compute_next_step(t, x, xd, u, p) -> SymbolGroup

# 积分后约束
constrain_continuous_states(t, x, xd, u, p) -> SymbolGroup
```

## `fly_ruler_core.integrator`

### `ContinuousODE`

```python
class ContinuousODE(Protocol):
    """积分器消费的紧凑向量场签名"""
    def __call__(self, t: Symbol, x: Symbol, /) -> Symbol
```

`ContinuousODE` 是积分器与编译模型之间的适配协议。编译器将 `CompiledModel.continuous_fn` 适配为该紧凑签名：接收时间 `t` 和全量存储向量 `x`，返回全量切空间速度。对 Euclidean 状态返回普通导数，对 SO3 状态返回 3 维 body/right-trivialized 角速度。

### 积分器基类

```python
class Integrator(ABC, Generic[Symbol]):
    def __init__(self, backend, dt, manifold_indices_plan)
    def step(self, t: Symbol, x: Symbol, ode_fn: ContinuousODE) -> Symbol
```

`step()` 仅负责从 `x[k]` 推进到 `x[k+1]`，接收紧凑的 `ode_fn(t, x) -> x_dot` 向量场，返回下一时刻的存储向量。它不接触 Phase 1/2 执行流程、约束函数或输出组装——这些在 `CompiledModel.discrete_fn` 中完成。

### `EulerIntegrator`

一阶欧拉法（`ODE1Integrator` 别名）。

### `MidpointIntegrator`

二阶 RK2 中点法。

### `HeunIntegrator`

二阶 Heun 显式梯形法（`ODE2Integrator` 别名）。

### `BogackiShampineIntegrator`

三阶 Bogacki-Shampine 方法（`ODE3Integrator` 别名）。

### `RK4Integrator`

四阶 Runge-Kutta（`ODE4Integrator` 别名）。

### `DormandPrince5Integrator`

五阶 Dormand-Prince 方法（`ODE5Integrator` / `DOPRI5Integrator` 别名）。

### `DormandPrince8Integrator`

八阶 DOP853 Dormand-Prince 方法（`ODE8Integrator` / `DOP853Integrator` 别名）。

## `fly_ruler_core.serializers`

System 拓扑序列化模块，将 System 对象序列化为 JSON 文件，供 `fly_ruler_graph` 可视化。

### `dump_system`

```python
def dump_system(system: System) -> SystemSchema
```

递归序列化 System 为 `SystemSchema` 对象，包含 blocks（含 `BlockDefinition` 完整端口信息）、subsystems、connections、exposed ports。

### `dump_system_to_file`

```python
def dump_system_to_file(system: System, filepath: str | Path) -> Path
```

序列化并直接写入 JSON 文件。

```python
from fly_ruler_core.serializers import dump_system_to_file

# 一行完成序列化 + 写入
dump_system_to_file(system, "my_system.json")
```

### Schema 类型

| 类型                | 说明                                                                     |
| ------------------- | ------------------------------------------------------------------------ |
| `SystemSchema`      | 递归 System 描述（name、blocks、subsystems、connections、exposed ports） |
| `BlockSchema`       | Block 实例（name、type_id、config、definition）                          |
| `ConnectionSchema`  | 连线（src/dst 为 `"owner::port_name"` 路径字符串）                       |
| `ExposedPortSchema` | 暴露端口（name、target 路径字符串）                                      |

`BlockSchema.definition` 直接来自 `BlockDefinition.model_dump()`，包含 `inputs`、`outputs`、`states`、`discrete_states`、`params` 五个字典。

## 相关页面

- [Std Python API](/api/std-api)
- [编译器](/dev/core/compiler)
