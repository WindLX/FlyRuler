# 复用标准块

`fly_ruler_std.blocks.continous` 与 `fly_ruler_std.blocks.discrete` 提供了一系列开箱即用的连续与离散标准块（如状态空间、传递函数、延迟与记忆元）。它们的配置由 Pydantic 模型严格校验，参数写错会在编译前立即报错。

对应示例：`packages/fly_ruler/examples/std/blocks.py`（总览）、`continuous.py`（连续块与 LPV）、`discrete.py`（延迟与 Memory）、`discrete_state_space.py`（离散 SS/LPV）。

## 最小可运行示例

在系统中使用标准块时，只需传入实例名与配置对象，然后像普通块一样连线与导出：

<<< @/../packages/fly_ruler/examples/std/blocks.py#01-blocks-1

编译并推进一步：

<<< @/../packages/fly_ruler/examples/std/blocks.py#01-blocks-2

当 `StateSpaceConfig` 只指定维数而不传入固定矩阵时，`A`、`B`、`C`、`D` 会自动成为运行期参数，可在运行时通过 `model.p.build({"Root.plant::A": ...})` 覆盖。

## 配置写法与实例名

所有标准块和 `GroundContact` 子系统的第一个位置参数都是**实例名**（用于生成完整路径），第二个参数是配置。配置类既可以直接导入，也可以通过块自带的 `.Config` 属性构造：

```python
from fly_ruler_std.blocks.continous import StateSpace, StateSpaceConfig

plant = StateSpace("plant", StateSpaceConfig(xdim=2, udim=1, ydim=1))
plant = StateSpace("plant", StateSpace.Config(xdim=2, udim=1, ydim=1))  # 等价写法
```

::: tip 区分定义与句柄

`.Config` 挂载在块定义类 `StateSpace` 上，不挂载在实例化后返回的 `BlockHandle` 上；即使采用关键字参数 `config=...`，实例名也必须提供。

:::

## 固定 SS 与 LPV 分开使用 {#固定-ss-与-lpv-分开使用}

根据系统矩阵是定常、参数可调还是随工况网格变化，标准库提供了清晰的分工：

1. **定常或参数可调系统（`StateSpace`）**：
   - 只传 `xdim`、`udim`、`ydim` 时，`A/B/C/D` 作为可调运行参数（`model.p`）。
   - 若矩阵固定不变，在 `StateSpaceConfig` 中同时传入 `A`、`B`、`C`、`D`（形状依次为 `(n,n)`、`(n,m)`、`(p,n)`、`(p,m)`），维度会自动推导，矩阵改值时需重新编译。

2. **变参数网格调度系统（`LPVStateSpace`）**：将网格轴 `grids`、四个节点表 `(*grid_shape, ...)` 以及插值/边界选项直接放入 `LPVStateSpaceConfig`：

<<< @/../packages/fly_ruler/examples/std/continuous.py#state-space-data

`LPVStateSpace` 通过 `rho:(网格轴数,)` 输入端口接收调度参数（分量顺序与 `grids` 一致）。你可以将其他状态（例如自带的 `x_out` 状态输出）或自定义表达式连回 `rho` 构成状态反馈调度，但避免将带直馈的输出 `y` 绕接成代数环。

::: details `LPVStateSpace` 插值策略与 `sparse=True` 稀疏压缩细节

- **插值与边界**：`method="linear"` 在内部节点默认取右胞并在表外沿端胞外推；`method="cubic"` 要求每轴至少 4 个节点，使用 not-a-knot 三次样条。设置 `boundary="clamp"` 会先将 `rho` 裁切到网格边界（范围外导数为零）。
- **稀疏压缩（`sparse=True`）**：仅作用于固定矩阵与固定节点表（压缩后转为静态矩阵资源，不占用 `model.p`）。`StateSpaceConfig.sparse=True` 压缩严格零项；`LPVStateSpaceConfig.sparse=True` 仅删除在所有网格节点上都严格为零的位置，保证插值与导数不丢失。运行期可调参数的 `StateSpace` 要求 `sparse=False`。
- **数据生命周期**：LPV 配置会保留 `float64` NumPy 数组引用，配置完成后请勿原地修改数组；持久化请使用 `artifacts.save/load`。

:::

### 离散版本与零阶保持

`fly_ruler_std.blocks.discrete` 同样提供了 `StateSpace` 与 `LPVStateSpace`，并共用同一套配置类型：

<<< @/../packages/fly_ruler/examples/std/discrete_state_space.py#discrete-state-space

- 连续版填入连续导数矩阵 $A, B$；离散版填入已经离散化的矩阵 $A_d, B_d$，状态存放在 `model.xd` 中，每步按 $x_{k+1} = A_d x_k + B_d u_k$ 更新（内部采用 `sample_at="start"`，每次 `discrete_fn` 仅提交一次）。
- 需要从连续矩阵转换时，可先在模型外调用 [`c2d(A, B, C, D, dt)`](/guide/analysis/linear-systems) 得到 $A_d, B_d$ 再传入离散配置，并确保 `ModelSettings.dt` 与离散化采样周期一致。

## 标准块速查表

| 类别 | 块名称 | 核心配置要点 |
| --- | --- | --- |
| 连续 | `StateSpace` | 维数（运行参数模式），或固定 `A/B/C/D` 与 `sparse` |
| 连续 | `LPVStateSpace` | `grids`、节点表、`method`、`boundary`、`sparse` |
| 连续 | `TransferFunction` | 传递函数分子 `num` 与分母 `den` 系数 |
| 连续 | `ZeroPole` | 零点 `zeros`、极点 `poles` 与增益 `gain` |
| 连续 | `BoundedIntegrator` | 状态维数 `xdim` 及输出上下界 |
| 连续 | `Derivative` | 维数 `xdim` 与近似微分滤波时间常数 `tau` |
| 离散 | `StateSpace` / `LPVStateSpace` | 共用配置；填入已离散的 `Ad/Bd`，状态位于 `model.xd` |
| 离散 | `Delay` | 延迟步数 `steps`、`shape` 与缓冲初值 `initial_value` |
| 离散 | `Memory` | `shape`、`initial_value` 与采样阶段 `sample_at`（默认 `"end"`） |

## 下一步

- [API 参考：std.blocks](/api/std/blocks/)：查看每个标准块与配置类的完整字段定义
- [分析线性系统](/guide/analysis/linear-systems)：使用 `c2d`、`lqr`、`poles` 配合标准块完成控制设计
- [混合状态的采样时刻](/guide/concepts/state-timing)：深入了解 `Memory` 与 `sample_at="start"/"end"` 的时序语义
