# 运行时与产物

运行时把三样东西组合起来：编译计划、生成模块与后端对象。它对用户暴露变量视图与执行函数，对内部负责所有权、形状与类型检查。

## CompiledModel 的构成

`python/fly_ruler_core/runtime/model.py` 定义运行时的全部数据结构：

| 类型 | 用途 |
| --- | --- |
| `CompiledModel` | 对外主体：`x`、`xdot`、`xd`、`u`、`p`、`y`、`effects` 视图，`continuous_fn`、`discrete_fn`、`constrain_fn`、`flow_fn`，维度属性 `n_x`、`n_xdot`、`n_xd`、`n_u`、`n_p`，以及 `to_numpy`、`dump` |
| `ModelDescription` | 人读模型描述：`name`、`execution_order`、`spaces`；`from_plan(plan, name=...)` 直接从计划构造 |
| `ModelInspection` | 排障入口：`sources`、`program_sources`、`system_ir`、`raw_plan`、`runtime_files`、`assets` |
| `TargetKind` | 产物种类枚举：Python、Native、NativeBatch 等 |
| `TargetProvenance` | 产物来源：`kind`、`backend`、内容 `key`、`batch_size` |
| `NumericalSettings` | `dt`、`integrator`、`so3_integrator`、`prune_unused`、`backend_options`、`casadi` |
| `OptimizationReport` | 只读的依赖切片开关、入口表达式根统计与已移除分支 |
| `StatePairInfo` | 状态与其导数的配对信息（`storage`、`tangent`），SO(3) 状态在这里体现 |
| `VariableSpaceDescription` | 变量空间的可读摘要 |

## 变量视图

`runtime/variable.py` 的 `VariableView` 是变量空间的唯一入口：`keys`、`names`、`infos`、`layout_rows` 是只读属性，`info`、`resolve`、`__getitem__`、`slice_for` 做路径解析，`build` 与 `read` 在「路径 → 值」与「扁平向量 → 路径」两个方向搬运数据。

内部按 `_VariableItem` 组织，每个变量的 `start`/`size` 来自计划里的布局（`layout.rs` 的产物），所以视图不需要自己算偏移。**视图只读计划，不读声明**——这是缓存命中时行为一致的前提。

`runtime/backend.py` 里的 `NumPyRuntime`、CasADi 的数值/符号运行时与 `JAXRuntime` 把 `RuntimeOps` 协议落到具体数组类型上；`runtime/functions.py` 的 `RuntimeFunctions` 与 `CasadiFunctionSet` 则承载连续、离散、约束与物理流函数，不携带编译分析。

## 执行函数与结果

| 类型 | 含义 |
| --- | --- |
| `StepFn` / `ContinuousResult` | 连续模型一步：返回 `xdot`、`xd_next`、`y`、`effects` |
| `DiscreteFn` / `DiscreteResult` | 离散模型一步：返回 `x_next`、`xd_next`、`y`、`effects` |
| `ConstrainFn` | 约束投影：把状态拉回允许集合 |
| `DefaultPFn` | 取默认参数向量 |

参数覆盖走 `model.p.build({路径: 值})`；未给的项用默认值。`to_numpy` 是显式的宿主转换，绝不隐式转换——后端数组保持后端类型，跨边界要写清楚。

## native 与批量模型

- `runtime/native.py` 的 `load_native_functions` 把编译好的扩展加载成运行时函数；`normalize_native_output` 与 `shared_time_buffer` 负责形状与缓冲区约束，`_NativeModule` 是扩展必须满足的接口。
- `runtime/batch.py` 的 `BatchModel` 与 `BatchVariableView` 是批量版本：每次调用的向量多一个批维（`(batch, dim)`）；时间序列另由调用方累积，`_BatchStep`、`_BatchDiscrete`、`_BatchConstrain`、`_BatchFlow` 分别包装连续、离散、约束和物理流入口。native 路径的批量大小由 `NativeBatchTarget` 固定进产物，运行期不能改；Torch 路径由 `TorchModel.batched(batch_size=B)` 在运行期创建视图（`runtime/torch_batch.py`），复用标量编译函数、保留自动微分依赖，provenance 为 `PYTHON_BATCH`。

## 积分器

`integrator/tableau.py` 维护显式 Runge-Kutta 的 `ButcherTableau` 与注册表，`get_tableau(method)` 按 `CompilerSpec.integrator` 取名。SO(3) 状态另有 `so3_integrator`（`"rkmk"` 或 `"projected"`），因为姿态不能按普通向量空间积分。

## 产物存储

`artifacts/store.py` 是内容寻址存储：

| 成员 | 作用 |
| --- | --- |
| `_ArtifactStore.content_key(...)` | 由系统 IR、数值设置与后端标识算内容键 |
| `publish` / `open` / `publish_plan` / `publish_program` / `locate_plan` / `locate_program` / `load_plan` | 分别定位、协调与发布 system/plan/program，program 身份使用 plan 活调用 |
| `lock` / `write_bytes` / `write_json` | 文件锁与原子写（避免并发编译写坏同一个目录） |
| `system_schema(...)` | 导出用于检查与内容寻址的规范 IR |

版本与布局分属不同层：物理缓存采用 `v2/<模型分组>/<kind>/<完整内容键>` 的阶段并列目录，外层 artifact manifest 是 schema 6；Python plan artifact metadata 与 `plan_summary.json` 是 schema 9，摘要带有变量布局；压缩的 Rust `CompiledPlan` envelope 是 schema 11。后端布局另写在 program artifact 的 `layout.json` 里，`save_model` 生成的 bundle 也会携带布局。各层分别校验版本，版本不符时报错并要求重新编译，不做「尽力兼容」。

`artifacts/io.py` 提供面向用户的归档接口：`staged_output`（先写临时目录再原子替换）、`save_model`、`read_model`、`ModelArchive`、`inspect_artifact` → `ArtifactInfo`、`numerical_settings`。

缓存命中和 bundle 加载先由 `read_model` 准备 `ModelArchive`，再由 `compiler/program_loading.py::restore_program` 消费；已准备的 plan、规范 IR、源码和 inspection 不重复构造。CasADi 直接反序列化共享 `function_graph.casadi`，不执行生成 Python 或重建资源。导出工程的内容键不含交付目录，PX4 的路径提示在复制到目标位置时生成；详见[产物生命周期](11-artifact-lifecycle.md)。

`CompiledModel.optimization` 与 `BatchModel.optimization` 根据 `settings.prune_unused` 和 `inspect.raw_plan` 生成报告。`removed_branches` 是所有入口都不可达的独立分支；`entries` 的根数统计则按入口分别计算，同一路径可能多次出现。编译警告汇总这两种不同口径，数字不是后端或 SSA 指令数。保存、加载和 CasADi 到 native 的转换沿用相同设置；artifact schema 不受支持时加载会要求重新编译。

## 排障顺序

1. `model.provenance`：产物是 Python 还是 native，来自哪个后端与内容键。
2. `model.settings` 与 `model.dt`：数值设置是否与预期一致。
3. `model.compilation_report`（编译期）：`cache_hit` 说明产物是复用还是重建。
4. `model.inspect`：`sources`、`runtime_files` 与 `raw_plan` 直接给出生成物与计划。
5. `model.dump()`：一次性打印模型摘要，便于贴进 issue。

## 改这一层要注意什么

- **视图与计划同步**：计划里新增变量空间，视图、批量视图与 native 加载三处都要跟上。
- **不要隐式转换**：跨后端边界一律显式 `to_numpy`。
- **批量与标量同源**：批量函数的语义要与标量一致，差异只在批维上。
- **原子写**：写产物必须走 `staged_output` 与 `write_bytes`，别直接 `open(...)`。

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
