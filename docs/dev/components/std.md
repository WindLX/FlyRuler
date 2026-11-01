# std 实现：分区、接口与扩展

`fly_ruler_std` 全部由 Python 写成，没有自己的 Rust 层：它的每一个块都用 core 的声明 API 表达方程，写完之后和你的模型代码走同一条编译路径。这页说明三个分区各自的边界、对外暴露的接口，以及给 std 加一个新块或新工具时要动哪些文件、跑哪些验证。逐层细节见各章。

## 章节导览

| 章节 | 内容 |
| --- | --- |
| [架构与分层](std/01-architecture.md) | 块、库与运行设施的分工与不变量 |
| [块实现](std/02-blocks.md) | 配置类、声明原语、参数与文档字符串 |
| [运行时导览](std/03-runtime.md) | 各工具的职责、配合与修改影响 |
| [环境包装](std/06-runtime-env.md) | 环境状态、后端和资源所有权 |
| [循环与任务](std/07-runtime-loop.md) | 调度不变量与记录任务集成 |
| [记录器与 Parquet 布局](std/08-runtime-record.md) | 行列排列、JSON 元数据、异步保存与回读 |
| [Graph 拓扑查看](graph.md) | 模型/产物输入、Python 服务生命周期与网页打包 |
| [库与求解器](std/04-libs-solvers.md) | 工程函数、配平与线性化的内部结构 |
| [扩展 std](std/05-extending.md) | 新增块与库的清单与门禁 |

## 深入实现的专题

| 专题 | 关键问题 |
| --- | --- |
| [标准块的配置与声明生命周期](std/09-block-lifecycle.md) | 配置与运行参数的区别，状态、方程和输出怎样进入模型 |
| [物理、坐标与数值约定](std/10-physics-conventions.md) | BODY/NED、矩阵/四元数、单位与 Signal/数值函数怎样配合 |
| [配平与线性化的工作点流程](std/11-working-point-solvers.md) | 键序、未知量、约束、工作点向量与状态变换如何对齐 |

## 按开发任务阅读

- 新增标准块：块实现 → 配置与声明生命周期 → 物理与数值约定 → 扩展 std；涉及新算子时继续进入 core 的编译与 lowering 专题。
- 修改环境或实时执行：运行时导览 → 环境包装或循环与任务 → 记录器与 Parquet 布局；明确谁推进时间、谁持有状态、谁保存数据。
- 扩展数据分析：记录器与 Parquet 布局 → core 变量视图与运行 ABI → Plot 的数据读取；不要仅凭记录文件的布局简写重建模型结构。
- 调整工作点求解：库与求解器 → 配平与线性化流程；把选择键的顺序、切片和结果矩阵作为同一条数据链核对。

## 架构原理

```mermaid
flowchart TB
    subgraph std["fly_ruler_std（纯 Python）"]
        blocks["blocks：15 个标准块<br/>声明期复用物理与动态"]
        libs["libs：工程函数与线性系统<br/>表达式函数 + 数值工具"]
        runtime["runtime：环境包装、记录、回读、循环<br/>配平与线性化"]
    end
    core["fly_ruler_core：声明 DSL、编译、后端 lowering"]
    backend["NumPy / CasADi / JAX / Torch 上的可执行函数"]
    std --> core
    core --> backend
```

三个分区共用同一份基础，但责任不同。

**blocks** 是声明期代码。每个块都是 `@fr.block` 装饰的工厂函数，运行方程只使用 core 声明与 Signal 运算，换后端不需要改块本身。声明期可以用 NumPy 校验静态矩阵或节点表，但不把运行方程绑定到 NumPy、CasADi 或 JAX 的实现。带配置的块在装饰时显式传 `config=ConfigType`，core 会检查回调首参数标注与配置类型一致，并把配置类型挂在 `BlockDefinition.Config` 上；实例名是调用时的第一个位置参数，例如 `StateSpace("plant", config)`，它会成为完整路径的一部分。

**libs** 分两类。`rotation`、`coordinates`、`atmosphere` 里接受 `Signal` 并返回 `Signal` 的函数是表达式函数，用来在块内构造符号表达式；`units` 与 `linear_system` 接受数组或标量，是离线计算用的数值工具，供你在设计阶段算 LQR、标准型或稳定性判据。

**runtime** 与编译结果打交道，不参与声明。它接收 `CompiledModel` 或后端数组，负责把每一步写进内存、再落盘成 Parquet、按完整路径读回，也提供固定频率的同步与实时循环、配平求解与线性化求解。`runtime.graph` 读取模型或产物的拓扑快照，提供 Python 服务与随包网页，不推进模型状态。

### 语义边界

- **单位与坐标系不外推**：std 不推断 SI 单位、不替你转换坐标系，模型必须显式声明自己用的约定；`units` 里的换算是显式调用。
- **标准块不包含具体飞机**：气动系数、推进模型、布局与控制映射留在模型包里；只有确实被多个模型共用的公式才下沉为 std 的块或函数。
- **块与函数保持后端中立**：不直接绑定某个后端实现，符号路径里不做 Python 真值分支，JAX 路径里避免数据相关分支与动态形状。
- **记录格式由模型布局决定**：`Recorder` 按 `CompiledModel` 的变量布局解释数组，列名写作 `类别:布局名称[分量]`，布局名称可能是路径简写；`Loader` 必须拿到同一个模型才能把列还原成路径。
- **运行时公共 API 是下游契约**：改动 `fly_ruler_std.runtime` 的公共签名要同步示例、下游模型与文档。
- **配平与线性化只依赖编译产物**：两个求解器读的是编译后的函数与布局，不重新解析你的声明。

## 公开接口

导入面按子包划分，`fly_ruler_std` 根模块本身只提供版本号。

| 子包 | 内容 | 导入方式 |
| --- | --- | --- |
| `fly_ruler_std.blocks.<分区>` | 按作动器、连续、离散、物理与风分组的标准块；公开清单见各分区 `__init__.py` | `from fly_ruler_std.blocks.continous import StateSpace` |
| `fly_ruler_std.libs.<模块>` | 大气、坐标、旋转、单位与线性系统工程函数 | `from fly_ruler_std.libs.atmosphere import atmos76` |
| `fly_ruler_std.runtime.<用途>` | 环境包装、记录、回读、循环、配平与线性化；各用途的公开清单见对应子包 `__init__.py` | `from fly_ruler_std.runtime.env import NumpyEnv` |

标准块按物理域分组，`SimpleActuator` 是一阶作动器；`Derivative`、`BoundedIntegrator`、`StateSpace`、`LPVStateSpace`、`TransferFunction`、`ZeroPole` 覆盖连续系统；`Delay`、`Memory` 以及 discrete 目录的 `StateSpace`、`LPVStateSpace` 覆盖离散系统；`RigidBody6DOFMatrix`、`RigidBody6DOFQuaternion`、`ConstantGravity`、`WGS84Gravity` 覆盖刚体与重力；`SteadyWind`、`WindShear`、`DrydenTurbulence` 覆盖风与大气扰动。地面接触是多接地点系统，位于 `blocks/physics/ground_contact.py`，由 `fly_ruler_std.blocks.physics` 分区 facade 导出。

运行时对象按用途分五组：

| 对象 | 关键成员 | 用途 |
| --- | --- | --- |
| `Recorder`、`AsyncRecorder` | `record`、`record_batch`、`save`、`samples`、`metadata` | 按模型布局把每步写入内存并落盘 |
| `Loader` | `get_x`、`get_y`、`get_dataframe`、`columns`、`batches`、`time_range` | 按完整路径、下标或时间区间读回记录 |
| `SimulationContext`、`LoopTask`、`SyncLoop`、`AsyncRealtimeLoop` | `run`、`stats`、`make_discrete_model_task` | 固定频率推进、阶段排序与超限统计 |
| `TrimSolver`、`LinearizationSolver` | `solve` | 求配平工作点与状态空间线性化 |
| `State`、`NumpyEnv`、`JaxEnv`、`JaxVectorizedEnv`、`CasADiEnv`、`CasADiVectorizedEnv`、`TorchEnv`、`TorchVectorizedEnv` | `reset`、`step` | 将已编译模型接成单环境或定长批量环境 |

`TrimSpec` 与 `LinearizationSpec` 是两者的配置模型，`TaskMode`、`OverrunPolicy`、`LoopStats` 是循环的配置与结果类型。逐模块的签名与示例见[API 参考](../../api/std/index.md)。

## 扩展点

路径相对 `packages/fly_ruler/`：

| 改动目标与源码位置 | 首先验证 |
| --- | --- |
| **新增或修改标准块**：`python/fly_ruler_std/blocks/<分区>/` | `just test-python-one tests/std/blocks` |
| **新增工程函数或数值工具**：`python/fly_ruler_std/libs/` | `just test-python-one tests/std/libs` |
| **记录写入与列布局**：`python/fly_ruler_std/runtime/record/recorder.py`、`layout.py` | `just test-python-one tests/std/runtime/test_record_loader_roundtrip.py` |
| **回读与路径映射**：`python/fly_ruler_std/runtime/record/loader.py`、`types.py` | `just test-python-one tests/std/runtime` |
| **循环与实时任务**：`python/fly_ruler_std/runtime/loop/` | `just test-python-one tests/std/runtime` |
| **环境状态与后端包装**：`python/fly_ruler_std/runtime/env/` | `just test-python-one tests/std/runtime/test_env.py` |
| **配平与线性化**：`python/fly_ruler_std/runtime/trim/`、`runtime/linearize/` | `just test-python-one tests/std/runtime/test_solver_paths.py` |

给 std 加一块新能力时，按这个顺序做，避免它只在当前用例里成立：

1. 写清方程、单位、维度、坐标系与错误行为，并记下推导依据或来源。
2. 确认它属于 std：多个模型都会用到、且不属于某一架飞机特有的气动或推进。
3. 用 core 的声明 API 写出块或函数，配置类保持 pydantic 模型，维度从配置字段推导。
4. 更新所在分区的 `__init__.py` 导出，并同步模型侧调用与文档。
5. 补一个独立于实现的回归：用解析解、手推递推或已知参考数据校验，而不是复述实现里的公式。

## 验证

| 命令 | 覆盖范围 |
| --- | --- |
| `just check` | std 的 lint、格式与类型边界 |
| `just test-python-one tests/std/blocks` | 标准块行为 |
| `just test-python-one tests/std/libs` | 工程函数与线性系统 |
| `just test-python-one tests/std/runtime` | 记录、回读、循环、配平与线性化 |
| `just test-python-one <path>` | 最窄验证，例如 `tests/std/runtime/test_loader.py` |
| `python examples/std/record.py` | 记录与回读示例可运行 |
| `python examples/std/rotation_matrix_6dof.py` | 六自由度旋转示例可运行 |

分层回归对应 `tests/std/` 下的目录：`blocks/`（标准块、重力、双 6DOF 实现与地面接触）、`libs/`（坐标、旋转、单位、线性系统与可微性）、`runtime/`（记录、回读、循环与求解器路径）；`integration/` 目前只有包声明，跨分区用例加在这一层。

记录与回读的修改看 `tests/std/runtime/test_record_loader_roundtrip.py` 的往返用例，以及 `test_loader.py`、`test_async_recorder.py` 对完整路径、重复局部名、批量与队列策略的覆盖。`atmos76` 的数值与边界单侧导数在 `tests/std/libs/test_differentiability.py`。配平与线性化需要 CasADi 后端，回归在 `tests/std/runtime/test_solver_paths.py`。`Derivative`、`BoundedIntegrator`、`TransferFunction`、`ZeroPole` 目前没有独立回归，改动它们时先补一条独立判据。

## 相关页面

- [core 实现](core.md)：std 依赖的声明、编译与后端 lowering
- [记录与回读](../../guide/runtime/recording.md)：`Recorder` 与 `Loader` 的使用方式
- [环境接口](../../guide/components/std/08-env)：reset/step、后端选择与批量形状
- [API 参考](../../api/std/index.md)：`fly_ruler_std` 的完整签名与示例
