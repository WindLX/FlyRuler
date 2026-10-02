# std：标准块、记录与回读

`fly_ruler_std`（导入名 `fly_ruler_std`）把搭模型时反复要用的东西做成可直接复用的能力：标准块、大气与坐标等工程函数、线性系统工具、配平与线性化，以及记录、回读和仿真循环。它和 core 同属 `fly-ruler` 发行；标准 Block 通过 core 编译到 NumPy、CasADi 或 JAX，工程函数与运行工具则按各自数值输入输出工作。读完这页你能用标准块搭出一个可编译的系统，逐点推进它，并把结果记录下来按完整路径读回。

## 用途

| 你想要的能力 | 入口 |
| --- | --- |
| 用现成的块写动态 | `StateSpace`、`TransferFunction`、`ZeroPole`、`BoundedIntegrator`、`Derivative` |
| 执行机构与离散环节 | `SimpleActuator`、`Delay`、`Memory` |
| 刚体、重力与地面 | `RigidBody6DOFQuaternion`、`RigidBody6DOFMatrix`、`ConstantGravity`、`WGS84Gravity`；地面接触系统从 `fly_ruler_std.blocks.physics` 导入 |
| 风与大气 | `SteadyWind`、`WindShear`、`DrydenTurbulence`，以及 `atmosphere.atmos76` |
| 坐标、旋转与单位 | `coordinates`、`rotation`、`units` |
| 线性系统工具 | `libs.linear_system` 下的 `analysis`、`design`、`canonical`、`transform` |
| 推进与计时 | `SyncLoop`、`AsyncRealtimeLoop`、`make_discrete_model_task` |
| 记录与回读 | `Recorder`、`AsyncRecorder`、`Loader` |
| 配平与线性化 | `TrimSolver`、`LinearizationSolver` |

std 不包含具体飞机的气动、推进与布局，这些留在各自的模型包里；它也不推断 SI 单位、不修正坐标系、不替你安排时间戳。

## 安装

std 与 core 装在一起：

```bash
pip install fly-ruler
```

```python
from fly_ruler_std.blocks.continous import StateSpace
from fly_ruler_std.libs import atmosphere
from fly_ruler_std.runtime.loop import SimulationContext, SyncLoop
from fly_ruler_std.runtime.record import Loader, Recorder
```

在源码仓库里工作用 `just setup`。

## 使用范式

### 用标准块搭系统

标准块像普通块一样实例化，配置类挂在块自己身上，写 `StateSpace.Config(...)`；实例名是第一个位置参数，这个名字会成为完整路径的一部分：

<<< @/../packages/fly_ruler/examples/std/workflow.py#block

被连上的块输入由连接决定，不再出现在系统的输入里；这页的例子里 `Root::u` 与 `Root::altitude` 是两个系统输入，`Root.plant::x` 是块内状态。

### 编译

编译方式和 core 一致，标准块只是替你写好了方程：

<<< @/../packages/fly_ruler/examples/std/workflow.py#compile

### 给出初值与参数

标准块的 `A`、`B`、`C`、`D` 是带默认值的参数，初值、输入与参数覆盖都按完整路径给出；没给值的路径取默认值或零：

<<< @/../packages/fly_ruler/examples/std/workflow.py#params

### 用循环推进

`make_discrete_model_task` 把编译好的模型包成一个任务，它从 `SimulationContext.state` 读 `x`、`xd`、`u`、`p`，把结果写回 `y` 与 `effects`；`SyncLoop` 按 `dt` 固定步长推进，任务在 `ctx.step` 自增之前执行：

<<< @/../packages/fly_ruler/examples/std/workflow.py#loop

需要实时节拍时换成 `AsyncRealtimeLoop`，它会按真实时间等待并给出 `LoopStats` 超限统计；`run_sync` 与 `run_async_realtime` 是少了显式循环对象的快捷入口。

### 记录与回读

`Recorder` 按编译后的布局解释数组，落盘成 Parquet 与元数据；`Loader` 需要同一个模型，才能把列还原成完整路径：

<<< @/../packages/fly_ruler/examples/std/workflow.py#record

<<< @/../packages/fly_ruler/examples/std/workflow.py#load

列名写成 `类别:完整路径[分量]`，例如 `x:Root.plant::x[0]`，所以重复的局部名也能区分。批量与异步写入见[记录与回读](../runtime/recording.md)。

### 用工程函数写方程

`libs` 里接收并返回 `Signal` 的函数是表达式函数，可以像数学函数一样直接写进块里，切换后端不用改代码：

<<< @/../packages/fly_ruler/examples/std/workflow.py#libs

同一目录下的 `units` 与 `libs.linear_system` 接收数组，是设计阶段做换算、判稳与综合用的数值工具。

### 配平与线性化

`TrimSolver` 求满足 `xdot = 0` 与输出上下界的工作点；`LinearizationSolver` 在给定工作点给出 `A`、`B`、`C`、`D`。两者都用完整路径指定工作点、约束与参数覆盖，路径写错会直接抛 `KeyError`；SO3 状态会自动附加单位范数或正交约束，且都要求用 `fr.Compiler(...).compile(builder, target=fr.targets.casadi)` 编译的 CasADi 模型。接口见 [API 参考](../../api/std/runtime/index.md)。

## 示例

- `packages/fly_ruler/examples/std/`：记录与回读、同步与实时循环、配平、二阶系统、旋转与六自由度；`just example-recorder` 与 `just example-rotation-matrix` 可直接运行
- [首个完整任务](../quickstart.md)：一次完整的记录与回读
- [记录与回读](../runtime/recording.md)：列名解析与批量回读

## 排障

| 现象 | 先查什么 |
| --- | --- |
| 实例化块时报错 | 标准块和自定义块都要求实例名作为第一个位置参数，例如 `StateSpace("plant", config)`；报错信息里会指出块类型 |
| 找不到变量路径 | 路径写全到块名与信号名（`Root.plant::x`），用 `model.x.names`、`model.p.names` 打印实际清单 |
| 数据对不上 | 单位与坐标系由模型显式声明，std 不做推断；检查输入是否按 `Root::u` 这类系统路径给了值 |
| 回读的列名找不到 | `Loader` 按完整路径映射列名，重复的局部名必须用完整路径区分 |
| 循环执行顺序不对 | 任务用 `stage` 与 `order` 排序，`wait_for` 只能等待同一步内更早的任务 |
| 实时循环追不上 | `OverrunPolicy` 与 `LoopStats` 给出超限统计，先确认业务时间与生命周期 |
| 配平不收敛 | 检查自由度、被配平变量与约束数量，以及初值是否落在合理区间 |

## 相关页面

- [记录与回读](../runtime/recording.md)：`Recorder` 与 `Loader` 的完整流程
- [core 组件](core.md)：std 依赖的声明、编译与后端
- [std 实现](../../dev/components/std.md)：能力分区、扩展与验证
