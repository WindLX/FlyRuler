# 运行时与产物

运行时把目标程序 `TargetProgram`、已绑定函数 `BoundProgram` 与独立执行提供者 `BackendRuntime` 组合起来。它对用户暴露变量视图与执行函数，对内部负责所有权、形状与类型检查。

## RuntimeInstance 的构成

`runtime/instance.py` 定义运行实例；模型事实在 `model/`，文件闭包在 `artifacts/`：

| 类型 | 用途 |
| --- | --- |
| `RuntimeInstance` | 对外主体：`x`、`xdot`、`xd`、`u`、`p`、`y`、`effects` 视图，`continuous_fn`、`discrete_fn`、`constrain_fn`、`flow_fn`，维度属性 `n_x`、`n_xdot`、`n_xd`、`n_u`、`n_p`，以及 `to_numpy`、`dump` |
| `ModelLayout` | 人读模型描述：`name`、`execution_order`、`spaces`；`from_plan(plan, name=...)` 直接从计划构造 |
| `BoundProgram` | 绑定侧执行函数与 CasADi 数值/符号适配，不携带源码或生成分析 |
| `TargetKind` | 产物种类枚举：Python、Native、NativeBatch 等 |
| `TargetDescription` | artifacts 所属的确定目标事实：`kind`、`backend`、内容 `key`、`batch_size`、`entries`、`prune_unused` 与实际 `block_modes` |
| `ModelSettings` | 模型的 `dt`、`integrator`、`so3_integrator`；`CompileOptions` 独立拥有生成策略 |
| `OptimizationReport` | 目标保存的有效裁切策略、逐入口保留根与全局移除根 |
| `StatePairInfo` | 状态与其导数的配对信息（`storage`、`tangent`），SO(3) 状态在这里体现 |
| `VariableSpaceLayout` | 变量空间的可读摘要 |

## 变量视图

`runtime/variable.py` 的 `VariableView` 是变量空间的唯一入口：`keys`、`names`、`infos`、`layout_rows` 是只读属性，`info`、`resolve`、`__getitem__`、`slice_for` 做路径解析，`build` 与 `read` 在「路径 → 值」与「扁平向量 → 路径」两个方向搬运数据。

内部按 `_VariableItem` 组织，每个变量的 `start`/`size` 来自计划里的布局（`layout.rs` 的产物），所以视图不需要自己算偏移。**视图只读计划，不读声明**——这是缓存命中时行为一致的前提。

`runtime/backend.py` 里的 `_NumPyRuntime`、CasADi 的数值/符号运行时与 `_JAXRuntime` 把 `RuntimeOps` 协议落到具体数组类型上；`runtime/functions.py` 的 `RuntimeFunctions` 与 `CasadiFunctionSet` 则承载连续、离散、约束与物理流函数，不携带编译分析。

## 统一初始化

`program.initialization.defaults("x" | "xd" | "p")` 解析该空间声明的默认值，`vector(...)` 按 `program.layout` 打包完整 `(N,)` 宿主向量。缺失切片填零，矩阵按行优先展平，不隐式归一化流形。每次返回独立可写数组；外置默认值由同一份 `program.assets` 按需读取。标量、批量、CasADi 数值/符号视图与 JSON 的 `defaults`、`initial_values` 都消费这份规则，而不是从生成函数推断模型初值。

## 执行函数与结果

| 类型 | 含义 |
| --- | --- |
| `StepFn` / `ContinuousResult` | 连续模型一步：返回 `xdot`、`xd_next`、`y`、`effects` |
| `DiscreteFn` / `DiscreteResult` | 离散模型一步：返回 `x_next`、`xd_next`、`y`、`effects` |
| `ConstrainFn` | 约束投影：把状态拉回允许集合 |
| `DefaultPFn` | 取默认参数向量 |

参数覆盖走 `model.p.build({路径: 值})`；未给的项用默认值。`to_numpy` 是显式的宿主转换，绝不隐式转换——后端数组保持后端类型，跨边界要写清楚。

## native 与批量模型

- `runtime/native.py` 的 `_load_native_functions` 把编译好的扩展加载成运行时函数；`_normalize_native_output` 与 `_shared_time_buffer` 负责形状与缓冲区约束，`_NativeModule` 是扩展必须满足的接口。
- `runtime/batch.py` 的 `BatchModel` 与 `BatchVariableView` 是批量版本：每次调用的向量多一个批维（`(batch, dim)`）；时间序列另由调用方累积，`_BatchStep`、`_BatchDiscrete`、`_BatchConstrain`、`_BatchFlow` 分别包装连续、离散、约束和物理流入口。native 路径的批量大小由 `NativeBatchTarget` 固定进产物，运行期不能改。

## 积分器

`integrator/_tableau.py` 维护显式 Runge-Kutta 的不可变 `_ButcherTableau`，`integrator/_catalog.py` 保存内置定义与只读名称索引。生成期通过 `_get_tableau(method)` 解析 `ModelSettings.integrator`；运行绑定使用已固化的源码或函数图，不查询目录。定义与时序见[固定步长积分](18-integrator.md)。SO(3) 状态另有 `so3_integrator`（`"rkmk"` 或 `"projected"`），因为姿态不能按普通向量空间积分。

## 模型程序、目标程序与运行实例

`model/program.py` 定义 `ModelProgram`，`artifacts/target.py` 定义 `TargetProgram`。前者持有检查后的既有 Rust plan、模型设置与规范拓扑，后者加入目标生成文件、生成选项与来源。`RuntimeInstance` 绑定可执行函数、运行对象和工作区；调用方仍持有当前仿真状态。

运行实例的 `.program` 返回可再次生成的模型，`.target_program` 返回可保存的目标。模型数值设置由 `ModelSettings` 决定，有效生成策略由目标的 `description.optimization` 记录；运行层的 `.layout`、`.settings` 与 `.artifact` 都从已有目标引用派生，不保存平行副本。

`artifacts.save` 保存程序与完整依赖，`artifacts.open` 按需读取描述和拓扑，`artifacts.read_program` 恢复模型程序，`runtime.bind` 绑定已保存目标。`projects.export` 单独负责源码工程。`OperationContext` 的 store 与缓存策略不由运行实例恢复。

外层清单为 schema 8 / layout 2，公开类型为 model-program、target-program、source-project；Rust plan envelope 写入 schema 12，支持读取 schema 11。保存闭包、内容身份与只读读取的细节见[产物生命周期](11-artifact-lifecycle.md)。

`ModelProgram.analysis` 保存与生成选项无关的逻辑根和逐计划入口依赖切片。根身份由 `block_path`、`kind`、`name` 共同确定，同名动力学和约束不会合并。生成阶段固定 `TargetDescription.optimization`：每个入口记录 `strategy`（`all` 或 `slice`）、全部根数量与实际保留根；`observe` 即使关闭全局裁切也使用切片。`removed_roots` 是所有入口均未保留的根。`RuntimeInstance.optimization` 与 `BatchModel.optimization` 仅转发这份事实，不重新分析计划。统计单位是逻辑表达式根，不是整个分支、CasADi 节点或机器指令。

## 排障顺序

1. `model.target_program.description`：产物是 Python 还是 native，来自哪个后端与内容键。
2. `model.settings` 与 `model.dt`：数值设置是否与预期一致。
3. `model.compilation_report`（编译期）：`cache_hit` 说明产物是复用还是重建。
4. `model.artifact.files` 与 `model.program.plan`：定位生成文件和规范计划。
5. `model.dump()`：一次性打印模型摘要，便于贴进 issue。

## 改这一层要注意什么

- **视图与计划同步**：计划里新增变量空间，视图、批量视图与 native 加载三处都要跟上。
- **不要隐式转换**：跨后端边界一律显式 `to_numpy`。
- **批量与标量同源**：批量函数的语义要与标量一致，差异只在批维上。
- **分阶段**：运行绑定不写产物、不调用 lowering；发布事务由 compiler/projects 编排，artifacts 提供暂存与提交机制。

## 验证

| 命令 | 覆盖 |
| --- | --- |
| `just test-python-one tests/core/test_runtime_bundles.py` | 运行时与产物归档 |
| `just test-python-one tests/core/codegen` | 生成模块的加载与执行 |
| `just test-python-one tests/core/test_runtime_batch.py` | native batch 加载与调用 |

## 深入源码

- [变量视图与运行 ABI](10-runtime-abi.md)：数组形状、路径、时序与批量执行。
- [产物与缓存生命周期](11-artifact-lifecycle.md)：内容键、文件角色、恢复与归档。

## 相关页面

- [编译与计划](03-compile-plan.md)：视图的数据来源
- [后端与代码生成](04-backends-codegen.md)：生成模块的形态
- [扩展 core](06-extending.md)：改动时的验证清单
