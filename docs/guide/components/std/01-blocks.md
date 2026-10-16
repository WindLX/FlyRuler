# 标准块与配置

对应主题：`std.continuous`、`std.discrete`。对应示例：`packages/fly_ruler/examples/std/blocks.py`。

标准块是写好了方程的普通块：声明方式和自定义块一样，但方程、状态与参数由配置决定。配置项是 Pydantic 模型，字段在实例化时校验，写错了在编译之前就会报错。

## 最小可运行

<<< @/../packages/fly_ruler/examples/std/blocks.py#01-blocks-1

四个块挂在同一层路径下：`Root.plant`、`Root.delay`、`Root.memory`、`Root.actuator`。`command` 同时接给四个块，`fr.export(...)` 把各自的输出暴露成系统输出。编译与单步推进：

<<< @/../packages/fly_ruler/examples/std/blocks.py#01-blocks-2

注意 `A`、`B`、`C`、`D` 是用 `model.p.build({"Root.plant::A": …})` 覆盖的**参数**：配置只决定维数与结构，具体矩阵在运行期给。

## 配置怎么给

标准块的第一个位置参数永远是实例名，第二个是配置。配置类既可以按类名导入，也可以从块本身取：

```python
from fly_ruler_std.blocks.continous import StateSpace, StateSpaceConfig

plant = StateSpace("plant", StateSpaceConfig(xdim=2, udim=1, ydim=1))
plant = StateSpace("plant", StateSpace.Config(xdim=2, udim=1, ydim=1))  # 等价写法
```

所有接收配置的标准 Block 和 `GroundContact` 子系统都提供精确的 `.Config` 类型。原有默认配置和显式导入的配置类仍可使用；例如 `StateSpace("plant")` 使用默认配置，`StateSpace.Config(xdim=2)` 只覆盖状态维数。

实例名进路径，所以同名块要起不同实例名；块内信号路径形如 `Root.plant::x`。`.Config` 属于定义对象，不属于调用后返回的端口句柄。Block 调用返回 `fr.BlockHandle`，子系统调用返回 `fr.SubsystemHandle`；即使使用 `config=`，实例名仍不能省略。

## 块一览

| 类别 | 块 | 配置要点 |
| --- | --- | --- |
| 连续 | `StateSpace` | `xdim`、`udim`、`ydim`；`A`、`B`、`C`、`D` 是运行期参数 |
| 连续 | `TransferFunction` | `num`、`den`（传递函数系数） |
| 连续 | `ZeroPole` | `zeros`、`poles`、`gain` |
| 连续 | `BoundedIntegrator` | `xdim`；输出带上下界 |
| 连续 | `Derivative` | `xdim`、`tau`（近似微分的时间常数） |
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
| 实例化时报校验错误 | 必填维度缺失或非正：`xdim`、`udim`、`ydim` 都必须大于 0 |
| 找不到变量 | 标准块的信号都在实例路径下：`Root.plant::x`；`model.x.keys` 打印真实清单 |
| 改了配置却没变化 | 维度与结构来自配置，矩阵与增益来自参数；覆盖参数要用 `model.p.build(...)` |
| 离散环节不动 | 用了 `continuous_fn` 或 `discrete_fn` 的返回值里没接 `xd_next` |
| 两个同名块冲突 | 实例名是路径的一部分，同层不能重名 |
| 限幅后行为不对 | `SimpleActuator` 的限幅作用在位置与速率上，检查上下界是否写反（下界必须小于上界） |

## 这一章用到的 API

- [标准块：连续](/api/std/blocks/continous/index)：`StateSpace`、`TransferFunction`、`ZeroPole`、`BoundedIntegrator`、`Derivative`
- [标准块：离散](/api/std/blocks/discrete/index)：`Delay`、`Memory`
- [标准块：作动器](/api/std/blocks/actuator/index)：`SimpleActuator`
- [声明接口](/api/core/api/index)：`fr.block`、`fr.system`、`fr.export`
- [运行与变量视图](/guide/components/core/04-run)：`model.p.build(...)` 与路径规则
