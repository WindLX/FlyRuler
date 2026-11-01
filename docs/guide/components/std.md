# std：标准块、工程函数与运行工具

`fly_ruler_std`（导入名 `fly_ruler_std`）把搭模型时反复要用的东西做成可直接复用的能力：标准块、大气与坐标等工程函数、线性系统工具、配平与线性化、记录与回读、仿真循环，以及把已编译模型接成单步环境接口的包装器。它和 core 同一个发行包；标准块经 core 编译到 NumPy、CasADi、JAX 或可选的 PyTorch，工程函数按各自的数值输入输出工作。读完这页你能用标准块搭出一个可编译的系统，逐点推进它，或通过环境的 `reset` / `step` 接口推进，再把结果记录并按完整路径读回。

## 用途

| 你想要的能力 | 入口 |
| --- | --- |
| 用现成的块写动态 | `StateSpace`、`LPVStateSpace`、`TransferFunction`、`ZeroPole`、`BoundedIntegrator`、`Derivative` |
| 执行机构与离散环节 | `SimpleActuator`、`Delay`、`Memory` |
| 刚体、重力与地面 | `RigidBody6DOFQuaternion`、`RigidBody6DOFMatrix`、`ConstantGravity`、`WGS84Gravity`、`GroundContact` |
| 风与大气 | `SteadyWind`、`WindShear`、`DrydenTurbulence`、`atmosphere.atmos76` |
| 坐标、旋转与单位 | `coordinates`、`rotation`、`units` |
| 线性系统工具 | `libs.linear_system` 下的 `analysis`、`design`、`canonical`、`transform` |
| 推进与计时 | `SyncLoop`、`AsyncRealtimeLoop`、`make_discrete_model_task` |
| 记录与回读 | `Recorder`、`AsyncRecorder`、`Loader` |
| 配平与线性化 | `TrimSolver`、`LinearizationSolver` |
| 单环境包装 | `State`、`FlyRulerEnv`、`NumpyEnv`、`JaxEnv`、`CasADiEnv`、`TorchEnv` |
| 向量化环境包装 | `FlyRulerVectorizedEnv`、`JaxVectorizedEnv`、`CasADiVectorizedEnv`、`TorchVectorizedEnv` |

环境包装只为已编译模型提供 `reset` / `step` 和状态容器；reward、done、策略、rollout 与 Gym 环境注册仍由调用者或 RL 包负责。std 不包含具体飞机的气动、推进与布局，这些留在各自的模型包里；它也不推断 SI 单位、不修正坐标系、不替你安排时间戳。

## 安装

std 不是独立发行包，装上 `fly-ruler` 就有了。安装与 extras 见[安装与环境](/guide/installation)：

```bash
uv add fly-ruler
```

## 最小闭环

一段五步的可运行流程：用标准块声明系统，编译，按完整路径给初值与参数，逐点推进，把每一步写进记录。

<<< @/../packages/fly_ruler/examples/std/workflow.py#block

`PlantSystem` 把 `StateSpace("plant", StateSpace.Config(xdim=2, udim=1, ydim=1))` 挂在 `Root.plant` 这个路径上，同时挂一个用 `atmos76` 在声明期取值的大气块；`A`、`B`、`C`、`D` 是运行期参数，用 `model.p.build({"Root.plant::A": …})` 按完整路径覆盖，因此同一个模型能跑不同的系统矩阵。

<<< @/../packages/fly_ruler/examples/std/workflow.py#loop

`SyncLoop` 按固定频率推进 `make_discrete_model_task` 生成的模型步，记录任务用 `wait_for=("model",)` 保证先推进再取值，`Recorder` 负责把每一步的 `x`/`y`/`u` 按编译布局写进 Parquet。

固定 SS 通过 `StateSpaceConfig` 提供矩阵和 sparse；网格调度使用独立 `LPVStateSpace`，表数据和插值策略全部放入 cfg，调度坐标通过 rho 输入；用户可以用 x_out 在外部构造状态反馈调度。连续与离散目录都有 SS/LPV 版本，均输出 x_out。用法见[标准块](std/01-blocks#固定-ss-与-lpv-分开使用)。

## 教程目录

| 章节 | 讲什么 |
| --- | --- |
| [标准块与配置](/guide/components/std/01-blocks) | 连续、离散、作动器与物理块的配置项与连接方式 |
| [循环与调度](/guide/components/std/02-loops) | `SyncLoop` 与 `AsyncRealtimeLoop` 的任务排序、超限策略与统计 |
| [记录与回读](/guide/components/std/03-record) | `Recorder` / `AsyncRecorder` / `Loader`，以及把数据交给 Plot |
| [物理与数学](/guide/components/std/04-physics) | 六自由度刚体、重力、地面、风与大气 |
| [线性系统工具](/guide/components/std/05-linear) | 可控可观性、LQR、极点配置、连续离散转换 |
| [配平与线性化](/guide/components/std/06-analysis) | 工作点求解、A/B/C/D 线性化结果与坐标导航转换 |
| [编译模型的环境接口](/guide/components/std/08-env) | 从 NumPy 单环境到 JAX 与 native 批量环境的 `reset` / `step` 用法 |
| [排障](/guide/components/std/07-troubleshooting) | 常见报错与检查顺序 |

## 模型拓扑查看

`from fly_ruler_std.runtime import graph` 提供编译模型与磁盘产物的只读拓扑网页。用法见 [Graph](/guide/components/graph)，Python 参考见 [Graph API](/api/std/runtime/graph/index)。

## 相关页面

- [安装与环境](/guide/installation)：`fly-ruler` 的安装方式与 extras
- [首个完整任务](/guide/quickstart)：从编译到记录的一条完整路径
- [core 组件](/guide/components/core)：std 依赖的声明、编译与后端
- [记录与回读](/guide/runtime/recording)：列名解析、批量与异步回读的通用约定
- [API 参考](/api/std/index)：全部公开函数与类型
- [std 实现](/dev/components/std)：能力分区、扩展与验证
