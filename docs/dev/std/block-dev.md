# Block 开发

标准 Block 遵循一致的开发模式。实现新 Block 需要两个核心部分：`Config` 和 `Block` 类。

## 基本结构

```python
from pydantic import Field
from fly_ruler_core import Block, BlockConfig, BlockDefinition, ForwardResult, MathBackend, SymbolGroup, System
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
            .declare_output("y", dim=(1,))
            .declare_state("x", dim=(config.param,))
            .declare_param("K", dim=(config.param, config.param))
        )

    def forward(self, t, x, xd, u, p) -> ForwardResult:
        return ForwardResult(
            y=SymbolGroup(y=self.backend.matmul(u.u, p.K)),
            x_dot=SymbolGroup(x=self.backend.zeros(config.param)),
        )
```

## `BlockDefinition` API

链式声明端口：

```python
.declare_input("name", dim=..., desc="...")      # 输入端口
.declare_output("name", dim=..., desc="...")     # 输出端口
.declare_state("name", dim=..., desc="..."       # 连续状态
               manifold=Manifold.QUATERNION)     # 可选流形约束
.declare_discrete_state("name", dim=..., desc="...")  # 离散状态
.declare_param("name", dim=..., desc="...")      # 参数端口
```

## `ForwardResult`

```python
@dataclass
class ForwardResult:
    y: SymbolGroup = None      # 输出
    x_dot: SymbolGroup = None  # 连续状态导数
    x_next: SymbolGroup = None # 离散状态更新
    monitor: SymbolGroup = None # 监测值
```

## 三个核心方法

Block 可以通过覆写以下方法定制行为：

| 方法                                          | 触发时机       | 用途                                         |
| --------------------------------------------- | -------------- | -------------------------------------------- |
| `forward(t, x, xd, u, p)`                     | 每步           | 计算导数、输出和离散状态更新（**必须实现**） |
| `compute_outputs(t, x, xd, u, p)`             | 需要输出时     | 额外输出计算（默认调用 `forward`）           |
| `compute_next_state(t, x, xd, u, p)`          | 需要离散状态时 | 离散状态更新（默认调用 `forward`）           |
| `constrain_continuous_states(t, x, xd, u, p)` | 积分器后       | 状态约束（如限幅）                           |

## 注册机制

`@register(category="...")` 将 Block 自动加入全局目录：

```python
from .registry import catalog
blocks = catalog()  # → {category: [metadata, ...]}
```

## `Config` 规范

- 继承 `BlockConfig`
- 字段使用 Pydantic `Field`，提供 `gt`/`ge` 等校验
- 配置决定端口结构（如 `xdim` 决定状态维度）
- 自动生成 JSON Schema 供外部发现

## 测试

```python
# 测试三种后端
@pytest.mark.parametrize("backend", [NumpyBackend, CasADiBackend, JAXBackend])
def test_my_block(backend):
    system = System(backend, name="test")
    block = system.add_block(MyBlock, name="b", config=MyBlock.Config(param=3))
    ...
```

## 相关页面

- [标准库架构](/dev/std/)
- [后端抽象](/dev/std/backend)
- [注册与发现](/dev/std/registry)
