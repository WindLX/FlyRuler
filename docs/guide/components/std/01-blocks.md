# 标准块与配置

`fly_ruler_std.blocks.continous` 与 `blocks.discrete` 提供连续与离散标准块；可执行示例为 `packages/fly_ruler/examples/std/blocks.py`。

标准块是写好了方程的普通块：声明方式和自定义块一样，但方程、状态与参数由配置决定。配置项是 Pydantic 模型，字段在实例化时校验，写错了在编译之前就会报错。

按主题运行时，连续标准块见 `packages/fly_ruler/examples/std/continuous.py`，延迟与 Memory 的三后端时序见 `packages/fly_ruler/examples/std/discrete.py`，离散 SS/LPV 见 `packages/fly_ruler/examples/std/discrete_state_space.py`。

## 最小可运行

<<< @/../packages/fly_ruler/examples/std/blocks.py#01-blocks-1

四个块挂在同一层路径下：`Root.plant`、`Root.delay`、`Root.memory`、`Root.actuator`。`command` 同时接给四个块，`fr.export(...)` 把各自的输出暴露成系统输出。编译与单步推进：

<<< @/../packages/fly_ruler/examples/std/blocks.py#01-blocks-2

配置未提供固定矩阵时，`A`、`B`、`C`、`D` 是用 `model.p.build({"Root.plant::A": …})` 覆盖的**参数**：配置只决定维数与结构，具体矩阵在运行期给。

## 配置怎么给

标准块的第一个位置参数永远是实例名，第二个是配置。配置类既可以按类名导入，也可以从块本身取：

```python
from fly_ruler_std.blocks.continous import StateSpace, StateSpaceConfig

plant = StateSpace("plant", StateSpaceConfig(xdim=2, udim=1, ydim=1))
plant = StateSpace("plant", StateSpace.Config(xdim=2, udim=1, ydim=1))  # 等价写法
```

所有接收配置的标准 Block 和 `GroundContact` 子系统都提供精确的 `.Config` 类型。原有默认配置和显式导入的配置类仍可使用；例如 `StateSpace("plant")` 使用默认配置，`StateSpace.Config(xdim=2)` 只覆盖状态维数。

实例名进路径，所以同名块要起不同实例名；块内信号路径形如 `Root.plant::x`。`.Config` 属于定义对象，不属于调用后返回的端口句柄。Block 调用返回 `BlockHandle`，子系统调用返回 `SubsystemHandle`；即使使用 `config=`，实例名仍不能省略。

## 固定 SS 与 LPV 分开使用

矩阵固定时，把 A/B/C/D 和 `sparse` 放进 `StateSpaceConfig`，再调用 `StateSpace("plant", cfg)`。四矩阵必须一起提供，形状分别为 `(n,n)`、`(n,m)`、`(p,n)` 和 `(p,m)`。维数自动推导；显式配置的维数若冲突会立即报错。配置可以序列化为 JSON/TOML，矩阵改值需要重新构建。

网格调度模型使用独立的 `LPVStateSpace("lpv", cfg)`：`grids`、四个 NumPy 节点表、插值、边界和 `sparse` 全部放在 `LPVStateSpaceConfig`。四个表的形状分别为 `(*grid_shape,n,n)`、`(*grid_shape,n,m)`、`(*grid_shape,p,n)` 和 `(*grid_shape,p,m)`，不需要另一个数据包装或资源工厂。

<<< @/../packages/fly_ruler/examples/std/continuous.py#state-space-data

标准 LPV Block 仅通过 `rho:(网格轴数,)` 输入接受外部调度，分量顺序与 grids 相同。用户可以把测量信号、其他状态或任意 Signal 表达式连接到 rho；示例先用 `norm(velocity)` 构造调度坐标，再展示 `x_out → 用户调度 Block → rho` 的状态反馈连接。`x_out` 是直接状态输出，core 可以正确调度这种回接；不要将带直馈的 y 绕接成真实代数环。没有 scheduling 回调、绑定协议或公开的内部调度 helper，模型专有的调度参数与表达式由用户自行声明。

四个状态空间 Block 都提供 `x_out:(n,)`，单位与状态相同。连续版本输出当前连续状态，`discrete_fn` 返回的 x_out 是积分后的状态；离散版本的返回输出读取提交前旧离散状态，下一状态以 `xd_next` 为准。

LPV 配置用于 Python 声明：float64 数组保留原存储，不转成大列表，配置完成后不要原地修改。它不是将大表展开到 TOML/JSON 的格式；持久化使用 `artifacts.save/load`，从最终 IR 与资源恢复。

`method="linear"` 默认在内部节点选择右胞，表外沿端胞外推；`method="cubic"` 每轴至少四点，采用 not-a-knot 三次样条并延续端多项式。设置 `boundary="clamp"` 会先将查询坐标裁切到网格范围，范围外对查询的导数为零。节点处导数服从底层插值所选分片。`state_name` 和各 `*_unit` 配置状态路径及端口元数据，不做单位换算。

### sparse 只作用于固定资源

`StateSpaceConfig.sparse=True` 压缩固定矩阵的严格零项；`LPVStateSpaceConfig.sparse=True` 仅删除所有节点均严格为零的位置，系数过零仍保留。固定矩阵及节点表经 core 矩阵资源与 `@` 求值，不占 `model.p`。资源存储选择不保证稀疏一定更快。

原来的 `StateSpaceConfig(xdim=..., udim=..., ydim=...)` 继续声明 A/B/C/D 运行参数，默认值、路径及更新方式不变。该模式要求 `sparse=False`：参数默认零值不代表以后始终为零，不能据此删除矩阵项。`fr.param` 没有稀疏结构声明；将参数包进 `matrix` 也不会让它成为可调稀疏矩阵。

### 离散版本与外部 ZOH

`fly_ruler_std.blocks.continous` 和 `fly_ruler_std.blocks.discrete` 各自导出 `StateSpace`、`LPVStateSpace`，实例化都只接收 cfg。两组共享配置类型；连续版的 A/B 是导数系数，离散版填入已经准备好的 Ad/Bd。离散状态在 `model.xd`，默认初值为零，可用 `xd.build({...})` 按完整路径覆盖。

<<< @/../packages/fly_ruler/examples/std/discrete_state_space.py#discrete-state-space

离散方程为 $x_{k+1}=A_dx_k+B_du_k$，LPV 则在步初的 rho 查询 Ad/Bd。离散 Block 使用 `sample_at="start"`，一次 `discrete_fn` 提交一次更新，不乘 dt，也不随 RK 子阶段重复提交。返回的 y 和 x_out 仍读取旧离散状态，下一状态从 `xd_next` 获取；若混合模型中的 rho/u 随连续状态变化，返回 y 会用积分端点 rho/u，但仍用旧离散状态。

需要零阶保持离散化时，在模型外显式调用 [`c2d(A, B, C, D, dt)`](05-linear)，再把 Ad/Bd 放入离散配置；ModelSettings 的 dt 应与准备矩阵的采样周期一致。不要把离散矩阵传入连续 Block 充当导数。LPV 节点离散化后再插值、以及步内冻结调度，都是调用者明确选择的近似。

`continuous.py` 保留原参数例子，并验证固定 SS、外部 LPV 和 x_out 反馈调度；`discrete_state_space.py` 验证离散参数 SS、固定 SS、LPV 的旧状态输出与下一状态。两份教学源均检查第二次真实构建的缓存命中，使用 `cache="reuse"`。

## 块一览

| 类别 | 块 | 配置要点 |
| --- | --- | --- |
| 连续 | `StateSpace` | 维数与运行参数，或配置中的固定 A/B/C/D 和 sparse |
| 连续 | `LPVStateSpace` | grids、节点表与 method、boundary、sparse 全部在 cfg |
| 连续 | `TransferFunction` | `num`、`den`（传递函数系数） |
| 连续 | `ZeroPole` | `zeros`、`poles`、`gain` |
| 连续 | `BoundedIntegrator` | `xdim`；输出带上下界 |
| 连续 | `Derivative` | `xdim`、`tau`（近似微分的时间常数） |
| 离散 | `StateSpace`、`LPVStateSpace` | 共享配置；A/B 填入已离散 Ad/Bd，状态在 model.xd |
| 离散 | `Delay` | `steps`（延迟步数）、`shape`、`initial_value`（填充每一级缓冲区） |
| 离散 | `Memory` | `shape`、`initial_value`（默认记忆值）、`sample_at`（候选采样阶段，默认 `"end"`） |
| 作动器 | `SimpleActuator` | `adim`、`is_trim`、`expose_params`、`gain`、`rate_limit`、`position_lower`、`position_upper`、`initial_position` |
| 物理 | `RigidBody6DOFMatrix` 等 | 见[物理与数学](/guide/components/std/04-physics) |

离散块把上一拍的值放在离散状态通道里，因此推进要用 `model.discrete_fn(...)`（它同时返回 `x_next` 与 `xd_next`）；只用 `continuous_fn` 时离散块不前进。

作动器配置是最能体现「配置决定方程」的一个：`position_lower` / `position_upper` 给出限幅，`rate_limit` 给出速率限制，`initial_position` 给出状态默认初始行程；`gain` 为 `None` 时不施加额外增益，`expose_params=True` 会把增益与限幅暴露成可调参数。

`SimpleActuator.initial_position` 由 `model.x.build()` 采用，`Delay` 和 `Memory` 的 `initial_value` 由 `model.xd.build()` 采用。`MemoryConfig(sample_at="start")` 在主步步初采样候选，默认 `"end"` 在步末采样；两者都在积分完成后提交，积分过程与返回输出都读取旧记忆值，详见[混合状态与输出时序](/guide/concepts/state-timing)。初值属于状态默认值，不是运行时参数；用完整路径向 `build(...)` 传值可以覆盖它们，推进模型不会自动重置状态。

## 边界与常见坑

| 现象 | 先查什么 |
| --- | --- |
| 实例化时报校验错误 | 参数模式维数须为正；固定四矩阵一起提供且形状一致 |
| 找不到变量 | 标准块的信号都在实例路径下：`Root.plant::x`；`model.x.keys` 打印真实清单 |
| 改了配置却没变化 | 参数模式用 `model.p.build(...)` 覆盖；固定矩阵或 LPV 表变化后重新构建 |
| 离散环节不动 | 用了 `continuous_fn` 或 `discrete_fn` 的返回值里没接 `xd_next` |
| 两个同名块冲突 | 实例名是路径的一部分，同层不能重名 |
| 限幅后行为不对 | `SimpleActuator` 的限幅作用在位置与速率上，检查上下界是否写反（下界必须小于上界） |

## 这一章用到的 API

- [标准块：连续](/api/std/blocks/continous/index)：`StateSpace`、`LPVStateSpace`、`TransferFunction`、`ZeroPole`、`BoundedIntegrator`、`Derivative`
- [标准块：离散](/api/std/blocks/discrete/index)：`StateSpace`、`LPVStateSpace`、`Delay`、`Memory`
- [标准块：作动器](/api/std/blocks/actuator/index)：`SimpleActuator`
- [声明接口](/api/core/api/index)：`fr.block`、`fr.system`、`fr.export`
- [运行与变量视图](/guide/components/core/04-run)：`model.p.build(...)` 与路径规则
