---
prev: false
next: false
---

# 术语表

这里集中解释 FlyRuler 文档中反复出现的核心术语：每条给出一句定义、英文或代码别名，以及首次展开讲解的指南入口。

## 建模与声明

| 术语 | 英文别名 | 定义 | 首次出现 |
| --- | --- | --- | --- |
| 声明期 | build time | `@fr.block` 与 `@fr.system` 函数体执行的阶段，只构建模型结构，不做数值计算。 | [声明式建模](/guide/concepts/modeling) |
| 运行期 | runtime | 调用编译产出的执行函数、逐步推进状态的阶段。 | [声明式建模](/guide/concepts/modeling) |
| 块 | Block | 用 `@fr.block` 描述的可复用单元，拥有自己的状态、参数与输入输出。 | [声明式建模](/guide/concepts/modeling) |
| 系统 | System | 用 `@fr.system` 描述的组合单元，实例化块、连接端口并导出输出。 | [声明式建模](/guide/concepts/modeling) |
| 用户算子 | user-defined operator、call | 用稳定数学定义和显式后端提供者接入 IR 的纯函数，其求值与导数规则由提供者实现。 | [接入自定义算子](/guide/modeling/operators) |
| 信号 | Signal、PySignal | 声明期表示物理量的符号对象，参与表达式构建，携带完整路径。 | [声明式建模](/guide/concepts/modeling) |
| 多线性插值 | multilinear interpolation | 在各轴相邻节点围成的胞内，按各轴线性权重的乘积组合角点值的插值方法。 | [查表与自动微分](/guide/modeling/expressions#查表与自动微分) |
| 插值胞 | interpolation cell | 每个坐标轴上一对相邻节点共同围成的网格区域。 | [查表与自动微分](/guide/modeling/expressions#查表与自动微分) |
| 张量积三次样条 | tensor-product cubic spline | 在规则网格上组合各轴三次样条基函数、使域内值及前两阶导数连续的插值函数。 | [多维 cubic](/guide/modeling/expressions#多维-cubic) |
| 连续状态 | continuous state | 由积分器推进的状态，用 `fr.state` 声明。 | [声明式建模](/guide/concepts/modeling) |
| 离散状态 | discrete state | 按步直接更新的状态，用 `fr.dstate` 与 `fr.next_step` 声明。 | [混合状态与输出时序](/guide/concepts/state-timing) |
| 输入端口 | input | 块或系统接收外部量的端口，用 `fr.input` 声明；写在系统函数体里时表示根输入。 | [声明式建模](/guide/concepts/modeling) |
| 参数 | param | 带默认值、可在运行期整体覆盖的量，用 `fr.param` 声明。 | [声明式建模](/guide/concepts/modeling) |
| 输出 | output | 对外暴露的量，用 `fr.output` 声明，也可以是新的组合表达式。 | [声明式建模](/guide/concepts/modeling) |
| 派生量 | effects | 每个仿真步都计算、但不进入状态与积分的量，用 `fr.effect` 声明。 | [声明式建模](/guide/concepts/modeling) |
| 状态约束 | constrain | 积分之后对状态做的替换，用 `fr.constrain` 声明，例如四元数归一化。 | [声明式建模](/guide/concepts/modeling) |
| 完整路径 | path | 由根系统名、实例名与端口名组成的唯一标识，形如 `Root.plant::x` 或 `Root::position`。 | [声明式建模](/guide/concepts/modeling) |
| 变量视图 | VariableView | 按完整路径读写初值、参数与运行期输入的对象。 | [运行与变量视图](/guide/runtime/run) |
| 符号表达式 | symbolic expression | 声明期由信号构成的表达式，只有结构没有数值，不能用 Python 真值分支判断。 | [声明式建模](/guide/concepts/modeling) |
| 表达式 DAG | expression DAG | 以有向无环依赖关系表示计算、允许多个操作数引用同一表达式体的符号图。 | [控制编译开销](/guide/delivery/compile-budget) |

## 编译与后端

| 术语 | 英文别名 | 定义 | 首次出现 |
| --- | --- | --- | --- |
| 编译 | compile | 将模型声明准备为模型程序、为明确目标生成文件，再绑定运行实例的过程。 | [选择数值后端](/guide/concepts/compilation) |
| 编译编排 | compiler | 准备模型程序并为明确目标生成目标程序的模块。 | [选择数值后端](/guide/concepts/compilation) |
| 模型依赖分析 | ModelAnalysis | 与生成目标及裁切选项无关的逻辑表达式根和逐计划入口依赖切片。 | [设置编译选项](/guide/delivery/compile-options) |
| 模型初始化 | ModelInitialization | 从模型默认值和资产解析显式取值、按规范布局打包初始向量的规则，不持有当前仿真状态。 | [运行与变量视图](/guide/runtime/run) |
| 模型设置 | ModelSettings | 随模型程序保存的积分器、步长与 SO(3) 积分设置。 | [选择数值后端](/guide/concepts/compilation) |
| 后端 | backend | 为生成函数提供数组操作与代码生成实现；内置 NumPy、CasADi、JAX target 由 `targets` 选择。 | [选择数值后端](/guide/concepts/compilation) |
| 降层 | lowering | 把编译计划翻译成某个后端代码的步骤。 | [选择数值后端](/guide/concepts/compilation) |
| 积分器 | integrator | 连续状态的推进方法，教学示例常用 `"euler"` 或 `"rk4"`。 | [选择数值后端](/guide/concepts/compilation) |
| 步长 | dt | 一次调用推进的时间长度（秒）。 | [混合状态与输出时序](/guide/concepts/state-timing) |
| 编译产物 | artifact | 编译后落盘的模型描述、计划与后端代码集合。 | [选择数值后端](/guide/concepts/compilation) |
| 产物存储 | store | 本次操作使用的可选持久存储，由 `OperationContext` 指定。 | [选择数值后端](/guide/concepts/compilation) |
| 缓存策略 | cache | 复用已有产物还是强制重新编译的选择（`"reuse"` / `"refresh"` / `"readonly"`）。 | [选择数值后端](/guide/concepts/compilation) |
| 执行切片 | execution slice | 按依赖闭包算出的“某个生成函数要保留哪些块的哪些表达式根”，结果按既有调度顺序排列。 | [设置编译选项](/guide/delivery/compile-options) |
| 表达式根 | expression root | 有名字的可计算条目（状态输出、动力学、更新、约束或 effect），也是依赖裁切与报告的最小单位。 | [设置编译选项](/guide/delivery/compile-options) |
| 依赖裁切 | prune_unused | 代码生成前按执行入口去掉不可达表达式根的策略，默认开启，不做代数化简。 | [设置编译选项](/guide/delivery/compile-options) |
| 优化报告 | OptimizationReport | 从编译产物模型上读取的只读裁切结果：有效策略、各入口保留的逻辑根与全局移除根。 | [设置编译选项](/guide/delivery/compile-options) |
| 执行函数 | discrete_fn | 每次调用推进一步的入口，输入 `(t, x, xd, u, p)`，返回新的状态、输出与派生量。 | [混合系统的十步响应](/examples/hybrid-system) |
| 诊断 | diagnostic | 包含级别、标识、消息和位置的模型检查结果；公共模型准备入口将错误汇总为 `ValueError`。 | [按现象查错](/reference/errors/) |

## 执行与数据

| 术语 | 英文别名 | 定义 | 首次出现 |
| --- | --- | --- | --- |
| 记录器 | Recorder | 将每步显式传入的样本收集到内存、并可保存为 Parquet 的对象。 | [记录与回读](/guide/runtime/recording) |
| 异步记录器 | AsyncRecorder | 在后台线程写盘、避免阻塞循环的记录器。 | [记录与回读](/guide/runtime/recording) |
| 回读 | Loader | 按完整路径把记录文件读回数组与表格的对象。 | [记录与回读](/guide/runtime/recording) |
| 记录文件 | filename | 一批记录的数据文件与同名元数据，文件名由记录时给出。 | [记录与回读](/guide/runtime/recording) |
| 元数据 | metadata | 记录文件旁描述列名、单位与时间范围的 JSON。 | [记录与回读](/guide/runtime/recording) |
| Parquet | — | 记录使用的列式文件格式，由 Loader 读回后可交给 Plot 画线。 | [记录与回读](/guide/runtime/recording) |
| 仿真循环 | loop | 按固定频率推进模型的运行设施，分同步与实时两种。 | [编排仿真循环](/guide/runtime/loops) |
| 实时循环 | AsyncRealtimeLoop | 按真实时间推进的循环，配合超限策略使用。 | [编排仿真循环](/guide/runtime/loops) |
| 超限策略 | OverrunPolicy | 一步没有按时跑完时继续、跳过还是报错的选择。 | [编排仿真循环](/guide/runtime/loops) |
| 配平 | trim | 求满足指定稳态条件和约束的状态、输入及参数工作点的过程。 | [求配平点与线性化](/guide/analysis/trim-linearize) |
| 线性化 | linearize | 在某个工作点求系统矩阵的过程。 | [求配平点与线性化](/guide/analysis/trim-linearize) |
| 状态空间 | state space | 用 `A`、`B`、`C`、`D` 描述线性系统的形式。 | [分析线性系统](/guide/analysis/linear-systems) |
| 传递函数 | transfer function | 用分子分母多项式描述线性系统的形式。 | [复用标准块](/guide/modeling/standard-blocks) |
| 批量视图 | BatchModel | 以固定批大小 `B` 组织模型变量和批量步进的运行对象。 | [固定批量扩展](/guide/delivery/artifacts#固定批量扩展) |

## 坐标系、单位与数值

| 术语 | 英文别名 | 定义 | 首次出现 |
| --- | --- | --- | --- |
| NED | North-East-Down | 北-东-地导航坐标系，第三轴指向当地向下方向。 | [坐标、载荷与大气](/guide/analysis/physics) |
| FRD | Front-Right-Down | 前-右-下机体坐标系。 | [坐标、载荷与大气](/guide/analysis/physics) |
| scalar-first 四元数 | `[w, x, y, z]` | 表示机体相对 NED 姿态的四元数，实部在前。 | [飞行器模型手册](/guide/handbooks#模型) |
| 物理流 | flow / flow_fn | 按指定时长推进连续状态、保持数字状态且不执行数字更新的有限时长映射。 | [运行与变量视图](/guide/runtime/run#可变时长物理流) |
| SO3 状态 | SO3 manifold | 声明为三维旋转的状态，配合流形约束与四元数归一化。 | [声明式建模](/guide/concepts/modeling) |
| 大气模型 | atmosphere | 由高度求温度、密度、压强等量的函数，默认 `atmos76`。 | [坐标、载荷与大气](/guide/analysis/physics) |
| 单位声明 | unit | 声明里记录的物理单位，库不做推断，也不自动换算。 | [坐标、载荷与大气](/guide/analysis/physics) |
| x64 | JAX 双精度开关 | JAX 默认使用 float32，FlyRuler 不自动启用 x64；需要 float64 时由调用者显式配置。 | [选择数值后端](/guide/concepts/compilation) |

## 仓库、工具与流程

| 术语 | 英文别名 | 定义 | 首次出现 |
| --- | --- | --- | --- |
| 统一发行名 | fly-ruler | 一次安装提供 core、std、Docs，以及 std 中的 Graph 与 Plot。 | [安装指南](/start/installation) |
| 导入名 | import name | Python 侧实际导入的包名，当前包括 `fly_ruler_core`、`fly_ruler_std` 和 `fly_ruler_docs`。 | [安装指南](/start/installation) |
| 模型包 | model package | 描述某一具体飞行器的包，例如 `fr_quad`、`fr_gtm`、`fr_f16`、`fr_evtol`。 | [飞行器模型手册](/guide/handbooks#模型) |
| 工作区 | workspace | uv 管理多个包与模型的仓库结构，见主仓根目录的 `README.md`。 | [开发者手册](/dev/) |
| 子模块 | submodule | 独立维护、通过 git submodule 引入的仓库：proto、PX4、fly_stick、viz。 | [开发者手册](/dev/) |
| 产物清单 | manifest | 编译产物目录里的索引文件，记录各部分与校验和。 | [查看模型连线](/guide/observe/graph) |
| 校验和 | checksum | 用于判断产物是否被改动的摘要。 | [查看模型连线](/guide/observe/graph) |
| 门禁 | gate | 提交前必须通过的检查集合，入口在 `justfile`。 | [开发者手册](/dev/) |
| Itemark | — | 记录工作事项、事实与术语的工具，记录在 `itemark-records/`。 | [开发者手册](/dev/) |
| fr-graph | — | 随 Python 包安装的模型拓扑查看命令，读取编译模型的磁盘产物。 | [查看模型连线](/guide/observe/graph) |
| fr-docs | — | 随 Python 包安装的离线文档阅读命令，提供与包同版本的本地站点。 | [离线阅读文档](/start/local-docs) |
| Plot | runtime.plot | Python 定义数据与面板、浏览器编辑呈现的交互曲线比较器。 | [绘制与比较曲线](/guide/observe/plot) |
| Plot 呈现配置 | Presentation | 描述绘图面板布局、曲线归属与可见性、样式、标题、坐标轴设置及联动关系而不包含曲线数据的可复用配置。 | [绘制与比较曲线](/guide/observe/plot) |
| 教学源 | source snippet | 被页面引用的可运行示例；core/std 教学源存放在 `packages/fly_ruler/examples/`。 | [按任务查找脚本](/examples/scripts) |

## 编译生命周期对象

声明结束交付模型声明，准备结束交付模型程序，目标生成结束交付目标程序；运行实例在绑定时创建。阶段职责见[系统架构](/dev/components/core/19-system-architecture)，使用流程见[选择数值后端](/guide/concepts/compilation)。

| 术语 | 英文别名 | 定义 | API 参考 |
| --- | --- | --- | --- |
| 模型声明 | `ModelDeclaration` | 拥有封口 Rust 声明、源资产快照及所用算子数学契约的独立声明结果。 | [`ModelDeclaration`](/api/core/model/declaration) |
| 模型描述 | `ModelLayout` | 模型路径、变量空间、执行顺序与状态配对等稳定事实的只读描述，不持有执行工作区。 | [`ModelLayout`](/api/core/model/layout) |
| 目标描述 | `TargetDescription` | 确定目标的种类、后端、数值配置、能力和依赖要求的不可变描述，不持有 provider 工厂或执行句柄。 | [`TargetDescription`](/api/core/artifacts/target#targetdescription) |
| 模型程序 | `ModelProgram` | 聚合检查后的计划、数值设置、规范布局、准备资源、资产及算子契约的后端无关模型程序。 | [`ModelProgram`](/api/core/model/program) |
| 目标程序 | `TargetProgram` | 一个模型程序面向确定目标生成并发布的文件闭包、有效配置与执行契约。 | [`TargetProgram`](/api/core/artifacts/target) |
| 源码工程 | `SourceProject` | 组合来源模型、确定工程描述和可独立构建文件闭包的可恢复交付对象。 | [`SourceProject`](/api/core/projects) |
| 运行实例 | `RuntimeInstance` | 已绑定目标函数、后端运行对象、求值工作区和资源所有权的一次运行上下文。 | [`RuntimeInstance`](/api/core/runtime/) · [`runtime.bind`](/api/core/runtime/loading#bind) |
| 操作上下文 | `OperationContext` | 本次编译或导出使用的显式 store、缓存模式与报告呈现设置，不属于模型数值语义。 | [`OperationContext`](/api/core/operation) |

## 相关页面

- [深度指南](/guide/) · [混合系统的十步响应](/examples/hybrid-system) · [API 参考](/api/) · [按现象查错](/reference/errors/) · [开发者手册](/dev/)
