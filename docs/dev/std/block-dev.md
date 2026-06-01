# Block 开发

标准 Block 遵循一致的开发模式。实现新 Block 需要两个核心部分：`Config` 和 `Block` 类。

## 基本结构

```python
from pydantic import Field
from fly_ruler_core import Block, BlockConfig, BlockDefinition, MathBackend, SymbolGroup, System
from .registry import register

class _MyBlockConfig(BlockConfig):
    param: int = Field(1, gt=0, description="...")

@register(category="MyCategory")
class MyBlock(Block[_MyBlockConfig, Symbol]):
    Config = _MyBlockConfig

    @classmethod
    def define(cls, config: _MyBlockConfig) -> BlockDefinition:
        return (
            BlockDefinition()
            .declare_input("u", dim=(config.param,))
            .declare_output("y", dim=(1,), source="input")
            .declare_state("x", dim=(config.param,))
            .declare_param("K", dim=(config.param, config.param))
        )

    def compute_input_dep_outputs(self, t, x, xd, u, p):
        return SymbolGroup(y=self.backend.matmul(u.u, p.K))

    def compute_derivatives(self, t, x, xd, u, p):
        return SymbolGroup(x=self.backend.zeros(config.param))
```

## `BlockDefinition` API

链式声明端口：

```python
.declare_input("name", dim=..., desc="...")      # 输入端口
.declare_output("name", dim=..., desc="...", source="input")  # 输出端口
.declare_state("name", dim=..., desc="..."       # 连续状态
               manifold="SO3")                    # 可选流形语义
.declare_discrete_state("name", dim=..., desc="...")  # 离散状态
.declare_param("name", dim=..., desc="...", default=...)  # 参数端口（建议提供安全默认值）
```

`source` 参数说明：
- `"state"`：输出仅依赖状态和离散状态（不依赖当前输入），可在 Phase 1 恢复
- `"input"`：输出依赖当前输入，必须在 Phase 2 按拓扑顺序计算

## 四个核心方法

Block 通过覆写以下方法实现计算逻辑：

| 方法                                          | 触发时机 | 用途                                                              |
| --------------------------------------------- | -------- | ----------------------------------------------------------------- |
| `compute_state_dep_outputs(t, x, xd, p)`      | Phase 1  | 计算 `source="state"` 且非自动透传的输出                          |
| `compute_input_dep_outputs(t, x, xd, u, p)`   | Phase 2  | 计算 `source="input"` 的输出（**至少实现 input 或 derivatives**） |
| `compute_derivatives(t, x, xd, u, p)`         | Phase 2  | 计算连续状态导数 `x_dot = f(t, x, xd, u, p)`                      |
| `compute_next_step(t, x, xd, u, p)`           | Phase 2  | 计算离散状态更新 `xd[k+1] = g(t, x, xd, u, p)`                    |
| `constrain_continuous_states(t, x, xd, u, p)` | 积分器后 | 状态约束（如限幅）                                                |

### 自动透传规则

以 `_out` 结尾且与状态同名的输出（如 `declare_state("x")` + `declare_output("x_out", source="state")`）会自动从状态中恢复，无需在 `compute_state_dep_outputs` 中实现。

### 返回值约定

每个方法返回 `SymbolGroup`，key 对应端口的 `name`：

```python
# compute_derivatives 返回的 key 对应 declare_state 的 name
return SymbolGroup(x=..., y=...)

# compute_input_dep_outputs 返回的 key 对应 declare_output 的 name
return SymbolGroup(y=...)

# compute_next_step 返回的 key 对应 declare_discrete_state 的 name
return SymbolGroup(mem=...)
```

## 注册机制

`@register(category="...")` 将 Block 自动加入全局目录：

```python
from .registry import catalog
blocks = catalog()  # → {category: [metadata, ...]}
```

## 参数默认值

`declare_param(..., default=...)` 可为参数提供安全默认值。默认值存在于 Python 元数据层，不参与 Rust 拓扑或布局计算；仅在 `CompiledModel.build_p()` 缺失参数时自动填充，没有 `default` 时补 `0`。

默认策略建议：

- 物理常量 → 使用常见工程默认值（如 `g0=9.80665`）
- 矩阵模型 → 默认静止中性系统（`A/B/D=0`，`C` 为矩形单位阵）
- 限幅类 → 使用较大有限边界（如 `±1.0e12`），避免默认夹零
- 除法分母 → 使用非零默认值（质量、惯量、时间常数等）

## `Config` 规范

- 继承 `BlockConfig`
- 字段使用 Pydantic `Field`，提供 `gt`/`ge` 等校验
- 配置决定端口结构（如 `xdim` 决定状态维度）
- 自动生成 JSON Schema 供外部发现

## 测试

```python
# 测试三种后端（JAX 为可选依赖，未安装时可跳过）
@pytest.mark.parametrize("backend", [NumpyBackend, CasADiBackend, JAXBackend])
def test_my_block(backend):
    if backend is None:
        pytest.skip("JAX not installed")
    system = System(backend, name="test")
    block = system.add_block(MyBlock, name="b", config=MyBlock.Config(param=3))
    ...
```

## 相关页面

- [标准库架构](/dev/std/)
- [后端抽象](/dev/std/backend)
- [注册与发现](/dev/std/registry)
