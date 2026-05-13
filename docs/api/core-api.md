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

    def build_x(self, values: dict) -> ndarray       # 构造连续状态向量
    def build_xd(self) -> ndarray                    # 构造零离散状态向量
    def build_u(self, values: dict) -> ndarray       # 构造输入向量
    def build_p(self, values: dict) -> ndarray       # 构造参数向量
    def get_x(self, flat: ndarray) -> dict           # 解构连续状态
    def get_y(self, flat: ndarray) -> dict           # 解构输出
    def get_u(self, flat: ndarray) -> dict           # 解构输入
    def discrete_fn(self, t, x, xd, u, p) -> tuple   # 离散时间步
    def continuous_fn(self, t, x, xd, u, p) -> tuple # 连续时间导数
    def dump(self) -> dict                           # 序列化
```

## `fly_ruler_core.core`

### `System`

```python
class System:
    def __init__(self, backend: type, name: str = "System")

    # Block 管理
    def add_block(self, cls, *, name: str, config: BlockConfig) -> Block
    # 连接
    def connect(self, src: PortDescriptor, tgt: PortDescriptor)
    # 端口暴露
    def expose_input(self, name: str, port: PortDescriptor)
    def expose_output(self, name: str, port: PortDescriptor)
```

`PortDescriptor` 可以是 `Symbol` 或端口路径字符串。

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

一阶欧拉法。

### `MidpointIntegrator`

二阶 RK2 中点法。

### `RK4Integrator`

四阶 Runge-Kutta。

## 相关页面

- [Std Python API](/api/std-api)
- [编译器](/dev/core/compiler)
