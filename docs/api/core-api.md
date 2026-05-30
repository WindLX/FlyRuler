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
class CompiledModel:
    backend: type          # 数学后端类型
    dt: float              # 时间步长
    x_keys: list[str]      # 连续状态键列表
    u_keys: list[str]      # 输入键列表
    y_keys: list[str]      # 输出键列表
    p_keys: list[str]      # 参数键列表
    xd_keys: list[str]     # 离散状态键列表
    layout: VectorLayout   # 向量布局
    execution_plan: ExecutionPlan  # 执行计划
    param_defaults: dict[str, Any] # 参数路径 → 默认值

    x, xd, u, p, y: VariableSpace   # 顶层变量空间

    # 推荐：用顶层变量名构造/读取
    model.u.build({"control_input": 0.5})
    model.p.build({"mass": 10000.0})
    model.y.read(y_flat)

    # 兼容：用完整 path 构造/读取
    def build_x(self, values: dict) -> ndarray       # 构造连续状态向量
    def build_xd(self) -> ndarray                    # 构造零离散状态向量
    def build_u(self, values: dict) -> ndarray       # 构造输入向量
    def build_p(self, values: dict) -> ndarray       # 构造参数向量（缺失参数用默认值或 0）
    def get_x(self, flat: ndarray) -> dict           # 解构连续状态
    def get_y(self, flat: ndarray) -> dict           # 解构输出
    def get_u(self, flat: ndarray) -> dict           # 解构输入
    def discrete_fn(self, t, x, xd, u, p) -> tuple   # 离散时间步
    def continuous_fn(self, t, x, xd, u, p) -> tuple # 连续时间导数
    def dump(self) -> dict                           # 序列化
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
    # 连接
    def wire(self, *connections: PortConnection)
    def connect(self, src: PortDescriptor, tgt: PortDescriptor)  # 兼容逐条连接
    # 端口暴露
    def expose_input(self, name: str, port: PortDescriptor)
    def expose_output(self, name: str, port: PortDescriptor)
```

推荐用 `system.wire(src >> dst)` 批量连接，`connect(src, dst)` 仍可用于底层或渐进迁移。

`system.interface.alias(name, port, *ports)` 可为编译后的 `model.u/y/x/xd/p` 提供顶层语义名。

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

### 积分器基类

```python
class Integrator:
    def step(self, t, x, xd, u, p, block_forward_fn) -> tuple[x, xd, y, monitor]
```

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

| 类型 | 说明 |
|------|------|
| `SystemSchema` | 递归 System 描述（name、blocks、subsystems、connections、exposed ports） |
| `BlockSchema` | Block 实例（name、type_id、config、definition） |
| `ConnectionSchema` | 连线（src/dst 为 `"owner::port_name"` 路径字符串） |
| `ExposedPortSchema` | 暴露端口（name、target 路径字符串） |

`BlockSchema.definition` 直接来自 `BlockDefinition.model_dump()`，包含 `inputs`、`outputs`、`states`、`discrete_states`、`params` 五个字典。

## 相关页面

- [Std Python API](/api/std-api)
- [编译器](/dev/core/compiler)
