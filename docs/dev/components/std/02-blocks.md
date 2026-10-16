# 块实现

一个标准块由「配置类 + 声明函数」组成：配置在声明期固定结构与默认参数，函数体只调用 core 的声明原语。`fly_ruler_std/blocks/continous/state_space.py` 同时展示运行参数和静态矩阵资源两条声明路径。

## 骨架

下面展示不提供固定矩阵的运行参数分支，省略单位与状态名称配置；`_zeros` 与 `_rect_identity` 的实现见源码，它们在声明期构造常量列表。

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
    fr.output("x_out", x, dim=(cfg.xdim,), description="Current continuous state")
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

## 普通 SS 与 LPV 的职责

`StateSpace` 只描述 $\dot x=Ax+Bu$、$y=Cx+Du$。`StateSpaceConfig` 的四个矩阵全部为空时，声明原来的 A/B/C/D 参数；四个矩阵一起提供时，检查有限值与形状并自动推导维数，然后用 `fr.math.matrix(..., sparse=cfg.sparse)` 声明固定资源。部分矩阵缺失会报错，不混合固定资源与运行参数。通过 `model_fields_set` 区分显式维数和默认值；例如显式 xdim=1 会拒绝二维固定矩阵，默认配置则推导为二维。

连续 `LPVStateSpace` 描述 $\dot x=A(\rho)x+B(\rho)u$、$y=C(\rho)x+D(\rho)u$，Block 签名只有 cfg。`LPVStateSpaceConfig` 包含 grids、A/B/C/D 数组、插值、边界、sparse 与元数据，声明前校验前导网格 shape 与尾部状态/输入/输出维数。float64 数组不复制为列表，配置不接受额外字段或函数；模型持久化走最终 IR 与资源，而不是序列化含 ndarray 的配置到 JSON/TOML。

所有调度均通过标准 rho 输入。用户自行声明调度 Block 或 Signal 表达式，`x_out` 是直接状态输出，可以在外部构造 rho(x_out) 再回接。编译器识别状态依赖，不把这种状态反馈误当作代数直馈环；JVP/HVP 保留整条状态到查询的路径。标准库不提供 scheduling 回调、绑定对象或公开的 lpv_state_space 表达式函数。

连续与离散的 `StateSpace`/`LPVStateSpace` 共四个 Block，全部输出 x_out:(n,) 并沿用状态单位。连续版本用 state/dynamics；离散版本用 dstate/next_step。私有 `_state_space_matrices` 与 `_lpv_matrices` 仅复用固定资源或参数的声明，不是供用户内部调度复用的公开函数。std 不另写矩阵、插值或稀疏内核。

### 稀疏结构来自静态数据

固定 SS 扫描固定矩阵的严格非零项；LPV 取所有节点非零位置的并集。结构与数值通过 core 的资源链路保存，局部矩阵表达式的 `@` 选择相应 lowering。参数矩阵仍是完整数组 ABI，当前没有稀疏结构元数据；默认值中的零不能证明未来更新的位置为零。因此参数模式拒绝 sparse=True，不根据默认值优化，也不伪造 Signal 稀疏标记。

### 离散递推与输出时序

`blocks/discrete` 的两个版本共享连续侧配置类型，但 A/B 必须是已经离散的 Ad/Bd。递推为 $x_{k+1}=A_d(\rho_k)x_k+B_d(\rho_k)u_k$，普通 SS 则矩阵不依赖 rho。步初采样候选在积分完成后提交，每次 discrete_fn 只推进一次，不把模型 dt 乘到递推式中。

输出 y 与 x_out 始终读提交前的 dstate，提交结果在 xd_next；continuous_fn 仅求值而不提交。混合模型的连续部分仍会推进，若 rho/u 来自连续状态，端点输出会使用端点 rho/u 与旧 dstate，不能把它当作对 xd_next 重算的输出。连续版 x_out 则随当前连续状态变化，因此 discrete_fn 的 x_out 对应积分后的连续状态。

矩阵指数和离散节点表由调用者在外部准备，例如使用 std c2d；先离散各节点再插值一般不等于在查询点求指数。Block 不自动 ZOH、不修改采样步长、不缓存额外的离散化过程。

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
