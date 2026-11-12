# 标准块的配置与声明生命周期

本章沿配置对象、块声明、编译变量布局和运行期调用追踪标准块如何成为模型的一部分；扩展块时据此选择状态、离散状态、参数、effects 或外部库函数。

## 阅读顺序

| 顺序 | 源码（相对 `packages/fly_ruler`） | 重点 |
| --- | --- | --- |
| 1 | `python/fly_ruler_std/blocks/continous/state_space.py` | 最小 Pydantic 配置、连续状态、参数、输出和导数声明 |
| 2 | `python/fly_ruler_std/blocks/discrete/memory.py`、`blocks/discrete/delay.py` | 离散状态默认值、离散更新和任意受限形状 |
| 3 | `python/fly_ruler_std/blocks/actuator/simple.py`、`blocks/continous/integrator.py` | 条件参数声明、状态与 effects 的不同用途 |
| 4 | `python/fly_ruler_std/blocks/physics/rigid_body_6dof.py`、`blocks/physics/ground_contact.py` | 真实物理块的结构开关、子块组合和端口路径 |
| 5 | `python/fly_ruler_core/api/_declarations.py`、`api/_definitions.py`、`compiler/generation.py` | 声明原语与编译后的变量布局 |
| 6 | `python/fly_ruler_core/runtime/instance.py`、`runtime/variable.py` | 编译模型向量、完整路径、构建和调用边界 |

## 从配置到运行值

配置未提供固定矩阵的运行参数路径中，`StateSpaceConfig` 的 `xdim`、`udim`、`ydim` 是 Pydantic 字段，`gt=0` 在构造配置时校验；随后 `@fr.block(config=StateSpaceConfig)` 的块函数按这些维度声明端口和变量。此时决定变量数量、形状与结构的是配置，`A`、`B`、`C`、`D` 的默认矩阵只是参数默认值。编译后，调用者仍可用完整参数路径在 `model.p.build(...)` 覆盖它们，但不能靠运行期参数把二维状态改成三维。

以 `StateSpace("plant", StateSpaceConfig(xdim=2, udim=1, ydim=1))` 为例，声明产生 `x:(2,)`、`u:(1,)`、`A:(2,2)`、`B:(2,1)`、`C:(1,2)`、`D:(1,1)` 和 `y:(1,)`；系统实例路径使它们分别成为 `Root.plant::x`、`Root.plant::A` 等。若父系统对输入使用 `fr.input("command", (1,))`，其路径是 `Root::command`。子块名属于变量键的一部分，完整键顺序可从编译模型的 `x.keys`、`xd.keys`、`u.keys`、`p.keys`、`y.keys` 读取，不能从 Python 源码声明顺序自行推断。

`StateSpaceConfig` 一起提供固定 A/B/C/D 时，从矩阵推导维数并声明静态资源，显式维数冲突会被拒绝。LPV 网格节点表放入 `LPVStateSpaceConfig`，独立 `LPVStateSpace` 只接收 cfg；调度只走 rho 输入，用户可在外部把直接状态输出 x_out 连接到自定义调度 Block 再回接。固定 SS 和 LPV 资源用法均不把矩阵放进运行参数向量，结构与求导见[普通 SS 与 LPV 的职责](02-blocks#普通-ss-与-lpv-的职责)。

连续状态用 `fr.state`，其右端由 `fr.dynamics({x: dx})` 声明；离散状态用 `fr.dstate`，下一采样值由 `fr.next_step({state: next_value})` 声明。`Memory` 令输出等于当前离散状态、下一值等于当前输入；`Delay` 把 `(steps, prod(shape))` 缓冲区移位后输出队尾。两者的配置初值成为 `model.xd.build()` 的默认初态，并非每步重置指令。

`fr.output` 把表达式纳入公开输出向量，`fr.effects` 声明求值时伴随产生的诊断/派生量，但 effects 不成为状态导数，也不会因此自动成为外部输出；是否导出应看父块如何处理这些值。比如 `ConstantGravity` 输出 NED 重力力，同时声明 `gravity_norm` effect。需要动态记忆的量选 state/dstate；需要作为模型接口读取的量选 output；只需随方程求值携带的诊断量才选 effects。

离散目录还提供 `StateSpace` 和 `LPVStateSpace`：共享配置但接收已离散矩阵，采用 dstate 与步初采样的 next_step。四个版本都有 x_out；连续版是当前连续状态，离散版是提交前的旧离散状态，下一状态通过 xd_next 返回。

## 实际数据流与扩展结构

```mermaid
flowchart LR
  cfg["Pydantic 配置"] --> decl["块声明：端口/状态/参数/方程"]
  decl --> ir["core 声明与 IR"] --> compiled["编译模型及按路径排列的向量"]
  value["参数默认值或 model.p.build 覆盖"] --> compiled
  compiled --> evaluate_model["continuous_fn / discrete_fn"]
  evaluate_model --> out["状态导数、下一状态、输出及 effects"]
```

当新能力要求独立状态、参数和端口时，落成 Block；只需在表达式中计算坐标、气动或大气量时，做接受 `Signal` 的库函数；纯离线设计矩阵运算则使用数组函数；驱动模型、求工作点或包装环境的逻辑属于 `runtime/`。例如 `RigidBody6DOFConfig.enable_external_mass` 在声明期选择将质量属性变成 `input` 还是 `param`，`enable_geodetic_output` 决定是否声明参考位置参数和地理坐标输出；这些开关会改变 IR 与变量布局，故不是运行期参数。`GroundContact` 则是系统组合：按接触点配置实例化多个接触 Block，再聚合力、力矩与接触数组。

```python
@fr.system
def Plant():
    command = fr.input("command", (1,))
    plant = StateSpace("plant", StateSpaceConfig(xdim=2, udim=1, ydim=1))
    command >> plant.u
    fr.export(position=plant.y)

p = model.p.build({"Root.plant::A": [[0.0, 1.0], [-2.0, -0.5]]})
```

此片段中的 `model` 由 `Plant.build("Root")` 编译得到。这里 `A` 的运行值改变导数数值而不改变键或形状；把 `xdim` 从 2 改成 3 则必须重新声明并编译模型。块实例名在同一父系统范围内要唯一，否则路径无法无歧义标识变量。

## 不变量与连带影响

- 配置验证结构与合法域，声明函数只描述结构和 Signal 方程；运行期覆盖只适用于已声明参数。
- 端口形状必须与 `fr.input`、`fr.state`、`fr.param`、`fr.output` 的声明维数一致；矩阵扁平化和变量键顺序由 core 布局管理。
- 方程必须覆盖所需连续或离散状态；effects 不替代状态或输出，块不自行推进积分器。
- 参数暴露开关、条件输出与维度字段都改变编译变量集；修改它们会连带影响调用代码中的完整路径、构建参数、测试初值及文档。
- 公共块增删端口需同步 std 导出、API 参考源 docstring、示例、下游模型和使用/开发手册。

扩展后优先用已知方程或解析解验证数值，再核对变量 keys、形状、默认值和参数覆盖；离散块需验证初始样本及一步更新，连续块需验证导数而非用其自身输出充当基准。

## 最窄验证

在 `packages/fly_ruler` 下先执行 `just test-python-one tests/std/blocks`，若改了特定测试则用 `just test-python-one tests/std/blocks/<测试文件>.py`；示例改动再执行 `just test-examples`。公共 API 注释改动后，在 `docs/` 下执行 `just api` 更新生成参考页，再运行根级 `just check-docs` 检查参考漂移。

## 相关页面

- [块实现总览](02-blocks.md)与[扩展 std](05-extending.md)：标准块模板和扩展清单。
- [状态声明与初始化（core 用户手册）](/guide/components/core/01-declare)、[模型编译与运行](/guide/components/core/03-compile)：声明语义与编译入口。
- [标准块用户手册](/guide/components/std/01-blocks)：块的实例化与常用配置。
- [物理、坐标与数值约定](10-physics-conventions.md)：标准物理块的具体坐标和数值语义。
