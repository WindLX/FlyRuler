# 块实现

一个标准块由「配置类 + 声明函数」组成：配置在声明期固定结构与默认参数，函数体只调用 core 的声明原语。`fly_ruler_std/blocks/continous/state_space.py` 是最短的一份完整样例。

## 骨架

下面展示声明函数的主体；`_zeros` 与 `_rect_identity` 的实现见源码，它们在声明期构造常量列表。

```python
class StateSpaceConfig(BaseModel):
    """线性状态空间模型的编译期配置。"""

    xdim: int = Field(1, gt=0, description="Dimension of state vector")
    """状态向量维数，必须为正整数。"""
    udim: int = Field(1, gt=0, description="Dimension of input vector")
    ydim: int = Field(1, gt=0, description="Dimension of output vector")


_DEFAULT_STATE_SPACE_CONFIG = StateSpaceConfig()


@fr.block(config=StateSpaceConfig)
def StateSpace(cfg: StateSpaceConfig = _DEFAULT_STATE_SPACE_CONFIG):
    """构造线性连续状态空间 Block。"""
    x = fr.state("x", (cfg.xdim,), description="System state")
    u = fr.input("u", (cfg.udim,), description="Control input")
    A = fr.param(
        "A",
        (cfg.xdim, cfg.xdim),
        default=_zeros(cfg.xdim, cfg.xdim),
        description="State matrix",
    )
    B = fr.param(
        "B",
        (cfg.xdim, cfg.udim),
        default=_zeros(cfg.xdim, cfg.udim),
        description="Input matrix",
    )
    C = fr.param(
        "C",
        (cfg.ydim, cfg.xdim),
        default=_rect_identity(cfg.ydim, cfg.xdim),
        description="Output matrix",
    )
    D = fr.param(
        "D",
        (cfg.ydim, cfg.udim),
        default=_zeros(cfg.ydim, cfg.udim),
        description="Feedthrough matrix",
    )
    y = C @ x + D @ u
    dx = A @ x + B @ u
    fr.output("y", y, dim=(cfg.ydim,), description="System output")
    fr.dynamics({x: dx})
```

要点逐条：

- **配置是 Pydantic 模型**，字段用 `Field(..., gt=0, description=...)` 做编译期校验；维度类约束在声明期就该失败。
- **默认实例**只构造一次并作为函数默认参数：不传配置时不去重复创建对象。
- **状态、输入、输出、参数**分别用 `fr.state`、`fr.input`、`fr.output`、`fr.param`；矩阵类参数用嵌套列表给默认值，运行期可用 `model.p.build(...)` 覆盖。
- **方程**写进 `fr.dynamics({x: rhs})`（连续）或 `fr.next_step({x: next_x})`（离散），不要自己写积分循环。
- **派生量**用 `fr.effects(...)`，它随步进一起算但不进状态导数。
- **块内不要出现后端判断**：需要区分后端时，把差异落在 core 的 lowering，而不是块里。

## 命名与路径

块函数名是文档与 API 页里的名字，实例名是路径的一部分：`StateSpace("plant", StateSpaceConfig(...))` 在根系统里产生 `Root.plant::x`。同一父块下实例名必须唯一。

## 参数与运行期覆盖

块里声明为 `fr.param` 的量都在 `model.p` 里，按路径读写：

```python
p = model.p.build({"Root.plant::A": [[0.0, 1.0], [-1.0, -0.5]]})
result = model.discrete_fn(0.0, x, xd, u, p)
```

哪些参数暴露成可调由块自己决定：像 `SimpleActuator` 那样用 `expose_params` 开关，`DrydenTurbulence` 那样逐项 `expose_*`，都是把「要不要可调」写成配置字段。

## 文档字符串即接口文档

`docs/api/std/...` 的页面由源码注释生成：

- 配置字段的 `description` 与紧随其后的中文文档字符串都会进 API 页；
- 块函数的 docstring 用 `Args:` / `Note:` / `Examples:` 小节，`Examples` 里的代码块会原样展示；
- 缺摘要或缺少小节注释会被 `just _report` 列出来，不要靠手写页面补。

## 什么时候该写成运行设施

如果一段逻辑不需要出现在 `model.x`/`model.u`/`model.p` 里，就不该是块：

| 需求                                     | 落点       |
| ---------------------------------------- | ---------- |
| 在表达式里被调用（大气、坐标、单位换算） | `libs/`    |
| 驱动时间、存数据、求工作点               | `runtime/` |
| 需要状态或参数                           | `blocks/`  |

## 验证

| 命令                                             | 覆盖                    |
| ------------------------------------------------ | ----------------------- |
| `just test-python-one tests/std/blocks`          | `tests/std/` 里的块测试 |
| `just test-python-one <path>`                    | 单个测试文件            |
| `python examples/std/rotation_matrix_6dof.py` 等 | 相关示例可跑            |

新增或改动块之后，至少要有一个用解析解或已知配平点做基准的测试，别用块自己的输出当基准。

## 深入源码

[标准块的配置与声明生命周期](09-block-lifecycle.md) 以真实标准块追踪配置、状态、参数和输出如何进入编译模型；[物理、坐标与数值约定](10-physics-conventions.md) 解释跨块组合需要保持的单位与坐标语义。

## 相关页面

- [架构与分层](01-architecture.md)：三个分区的边界
- [库与求解器](04-libs-solvers.md)：工程函数怎么写
- [扩展 std](05-extending.md)：完整清单与门禁
