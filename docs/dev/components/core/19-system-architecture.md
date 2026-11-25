# 系统架构：阶段产物与职责

本章定义 `fly_ruler_core` 的目标架构：声明、模型准备和目标生成分别交付独立的数据对象；编译流程组织转换，存储层保存事实，运行时绑定已有目标。对象契约、所有权与依赖方向以本章为准；当前可调用签名与保存格式分别见 [API 参考](../../../api/core/index.md)和[产物生命周期](11-artifact-lifecycle.md)。

用户代码统一使用 `import fly_ruler_core as fr`。包根显式提供声明函数和配置对象，并以 `fr.compiler`、`fr.targets`、`fr.runtime`、`fr.artifacts`、`fr.projects` 保留各阶段的命名空间；这些入口引用所属模块的同一对象，不增加包装层。core 内部仍依赖对象所属模块，不反向依赖用户入口。统一入口默认加载声明和运行模块，包括 Rust 扩展与 NumPy；后端绑定、执行资源创建和代码生成仍由显式阶段操作触发。

## 从模型声明到独立执行

系统通过三个交接面隔离生命周期。每次交接都交付下一阶段需要的完整数据，而不是要求下游继续访问上游的回调、活动作用域或全局注册状态。

```text
Python 声明函数
    │ API 执行回调，直接写入 Rust builder
    ▼
ModelDeclaration：封口声明 + 源资产 + 算子数学契约
    │ compiler.prepare，结合 ModelSettings
    ▼
ModelProgram：检查后的计划 + 布局/初始化/分析 + 数值设置 + 准备资源
    ├ compiler.compile，结合目标请求与生成选项
    │   ▼
    │ TargetProgram：确定目标 + 执行契约 + 已发布文件闭包
    │   │ runtime.bind，检查环境并加载实现
    │   ▼
    │ RuntimeInstance：绑定函数 + 数组操作 + 独立工作区
    │
    └ projects.export，生成独立工程
        ▼
      SourceProject：来源模型 + 工程描述 + 源码文件闭包
        │ 使用目标 CMake/PX4 工具链构建
        ▼
      C++ 库或 PX4 模块：显式状态缓冲区上的执行入口
```

`ModelProgram`、`TargetProgram` 和 `SourceProject` 都可以独立保存、恢复。完整模型程序身份由领域函数统一定义，准备流程生成，读取器校验；它覆盖实际布局与准备资源，不仅是底层计划身份。恢复模型后可以生成另一目标；恢复目标后可以直接绑定，不经过声明、准备或生成。工程导出从模型程序生成或从兼容目标复用已有图，交付 `SourceProject`；工程的 CMake、colcon 构建不属于导出操作。

Python 编译编排与后端 lowering 保留在 Python。Rust 继续承担模型结构、IR、静态检查、规划与布局，FFI 负责类型转换和调用接入。系统不维护平行的 Python 建模图，也不要求无 Python 编译引擎。

## 三个交接面的数据对象

### ModelDeclaration：声明已经完整，解释尚未固定

`model/declaration.py` 定义 `ModelDeclaration`。API 负责生产，模型层拥有其契约。对象持有封口的 Rust 声明结果，而不是继续暴露可写 builder。

| 信息         | 含义                                                 |
| ------------ | ---------------------------------------------------- |
| 声明 IR      | 系统层级、Block、表达式、连接、变量、状态更新和约束  |
| 声明元数据   | 完整路径、维度、dtype、单位、说明和默认值引用        |
| 源资源声明   | 资源种类、网格、采样值引用、插值方法和边界规则       |
| 源资产       | 本次声明引用的数值快照，包含字面量、默认值和资源数据 |
| 算子数学契约 | 实际调用的算子身份、版本、输入输出及属性约束         |
| 来源         | 用于定位声明错误和展示拓扑的来源信息                 |

声明结束时，作用域已经关闭，输入已规范化，能够在声明现场判断的错误已经报告。调用方随后修改原数组、释放配置对象或离开作用域，不改变声明内容。数据所有权随对象交接；底层数组不通过可写别名泄漏。

声明不包含规范向量偏移、执行计划、积分设置、目标布局、后端实现函数和运行工作区。跨 Block 检查、调度和规范布局由准备阶段确定。声明对象首先是内存中的交接契约，不另设公开的声明保存格式。

### ModelProgram：模型解释已经确定

`model/program.py` 定义 `ModelProgram`。准备流程组合既有 Rust 编译能力、资源数学准备和模型设置，交付与目标后端无关的完整模型程序。

| 信息 | 含义 |
| --- | --- |
| 已检查计划 | 无结构错误的 Rust 计划，包含连接、执行关系、切片与规划结果 |
| ModelSettings | 固定的 dt、积分方法、SO(3) 推进方式；方法已经解析并验证 |
| ModelLayout | 路径、变量空间、公开向量布局、执行顺序与状态/切空间配对 |
| ModelInitialization | 显式默认值解析与完整初始向量打包；不持有活跃状态 |
| ModelAnalysis | 逻辑表达式根及逐计划入口依赖切片，不受目标裁切策略影响 |
| 准备资源 | 数学含义确定的后端无关资源表示 |
| 源信息与资产 | 可追溯的源拓扑、源资源和独立资产所有权 |
| 算子要求 | 数学契约及调用属性，不包含提供者函数对象 |
| 身份 | 底层计划身份与完整模型程序身份，二者含义分开 |

Rust 计划决定结构、布局与调度；`ModelLayout` 是它的只读投影，不独立维护另一套布局。数学资源、设置和计划共同组成模型程序事实。构造模型程序时从规范计划编码恢复计划，并统一派生布局、分析、初始化和完整身份；调用方不能另传一份不同的布局或 program_key。序列化计划字节与内存计划不允许分别修改。

规范布局固定公开变量的路径、顺序、起始位置、大小与维度，覆盖连续/离散状态、输入、参数、输出和 effects。状态存储坐标与切空间导数显式配对。目标内部可以裁剪临时量或改变存储方式，但必须保持公开契约，必要的映射由生成器负责。

同一声明可以配合不同 `ModelSettings` 产生不同模型程序。底层 Rust 计划可复用，完整模型程序身份仍包含数值设置。初值来自模型默认值与显式覆盖的打包，不把当前仿真状态保存进模型程序。

模型准备成功不代表所有目标都支持该模型。自定义算子的某个后端实现缺失、目标不支持某项能力，均在对应目标生成时报告。保存和恢复模型程序不要求原建模回调或原提供者实现存在。

### TargetProgram：目标实现已经发布

`artifacts/target.py` 定义 `TargetProgram`、`TargetDescription` 和目标执行契约。目标程序是已发布文件闭包的类型化视图，不是生成器或执行实例。

| 信息     | 含义                                             |
| -------- | ------------------------------------------------ |
| 来源模型 | 对应的 ModelProgram 及其完整身份                 |
| 确定目标 | 后端、目标种类、批量设置与平台要求               |
| 有效配置 | 已解析的实际生成选择；生成请求可作为来源附属记录 |
| 执行契约 | 实际可用入口、输入输出空间、形状、类型和调用条件 |
| 文件闭包 | 图、源码、二进制、资源及可搬迁依赖关系           |
| 生成来源 | 影响实现的生成器版本、工具链及提供者修订         |
| 目标身份 | 对模型、有效配置、实现依赖及目标要求的关联       |

`CompileOptions` 描述请求，不作为恢复目标时需要再次解释的输入。例如 `block_mode="auto"` 是请求；实际 Block 表示选择属于生成结果。逐入口裁切结果进入 `description.optimization`，Block 的实际表示及选择依据进入 `description.block_decisions`。运行实例仅转发，不根据请求重新推导。缓存命中、耗时与本次操作事件进入 `compilation_report`；从路径恢复时没有生成操作，报告为 `None`，不重建虚假的历史耗时。

入口契约统一描述 continuous、discrete、constrain、observe、flow 的实际可用性。每个入口关联规范变量空间，并说明时间、步长或持续时长参数、结果时序、批量规则与资源条件。目标事实只记录与规范模型描述的差异，不复制第二套变量清单。下游不根据后端名称猜测入口是否存在。

目标闭包显式声明外部依赖：Python 数值包、运行提供者、平台、架构与 ABI。完整闭包不等于没有环境要求；它意味着加载要求可检查，不依赖生成进程中碰巧存活的对象。

native 目标包含构建完成的模块；独立源码工程是 `SourceProject`，不作为可绑定目标。`TargetProgram` 不持有动态库句柄、已加载函数、可写数组或工作区。其文件所有者负责保持目录有效；读取器或运行实例持有必要引用，临时目录的释放不能使仍然存活的对象失效。

### SourceProject：可恢复的源码交付分支

`artifacts/project.py` 定义 `SourceProject`、`ProjectDescription` 与 `CppInterface`。`projects.export` 负责生成，`artifacts.save/read_project` 负责保存和恢复。工程组合自己的 `program`、确定 `description` 和完整 `artifact`，不持有另一份 Python 目标或活动生成器。模型资产从工程闭包恢复，删除原缓存不影响交付。

`ProjectDescription` 固定实际工程名、库目标、模块名、构建系统、最低工具与语言要求、资源和浮点方式、执行契约及生成事实。Python ABI 和导出主机平台不成为源码工程的部署要求。路径和构建提示从当前位置派生，README 不写绝对生成路径。

生成 C++ 库通过 `settings/layout/execution/generation` 暴露同一份只读模型事实，数值 ABI 继续使用显式缓冲区。`initialize` 使用模型初始化规则，把默认值复制到调用者持有的 x/xd/p。大默认值进入既有资源包，不进入数学图或巨大 C++ 字面量；私有工作区和资源在构造时建立，运行调用不隐式加载或分配。

`description.cpp` 交付带工程身份的公共头、限定 Model 类型、构造方式与 C 符号前缀；`library_target` 独立于显示名，PX4 的 `module_target` 与数学库分开。C++ 支持类型、C 内核、资源与 vendor 全部按工程隔离；模型实例拥有独立工作区，调用方拥有状态与时间，不同实例可并行，同一实例串行。

库存定义源码、头文件、资源、模型闭包和构建入口。保存只复制库存文件并保留相对位置，不收集用户后续 build、install、log。恢复验证版本和库存后直接组合对象，不执行声明、lowering、构建或提供者注册。重新生成另一目标则从 `project.program` 出发，重新满足生成依赖。

## 模块职责与依赖

| 模块 | 拥有的职责 | 允许依赖 | 排除项 |
| --- | --- | --- | --- |
| model | 声明与模型程序契约、数学不变量、规范描述、资产所有权 | Rust 领域类型、NumPy、基础工具 | API、compiler、codegen、artifacts、runtime |
| api | Python 语言适配、回调、作用域、输入规范化、声明封口 | model、Rust builder、数学契约检查 | 后端生成、编译缓存、运行绑定 |
| operators | 显式后端实现注册、修订与能力、阶段要求和函数快照 | model、所选数值后端 | compiler、runtime、隐式提供者导入 |
| compiler | 准备、目标选择、身份输入组装、生成/构建与发布编排 | model、codegen、artifacts、目标请求、提供者 | 原 Python 回调、活动声明环境 |
| codegen | 目标分析、lowering、图、代码和目标资源布局 | model、artifacts 叶子契约、目标请求、提供者、integrator、_numeric | compiler、runtime、声明注册状态 |
| artifacts | 格式、编解码、文件闭包、读取、保存、锁和原子发布 | model、文件系统、格式所需第三方库 | compiler、codegen、runtime、隐式生成 |
| runtime | 加载、提供者绑定、数组适配、实例工作区、执行 | model、artifacts、执行提供者、_numeric | compiler、codegen、目标发布 |
| projects | 模型/已有目标的工程导出编排 | model、artifacts、codegen、共享构建前生成能力 | 数值实例、隐式工程构建、部署操作 |

```text
api ───────────────────────────→ model → Rust 领域类型
compiler → codegen → artifacts → model
    └─────────────→ artifacts
runtime ──────────→ artifacts + model
projects ─────────→ codegen + artifacts + model
```

箭头表示使用关系，不是阶段先后。`codegen → artifacts` 用于 `ArtifactDraft`、文件角色与图编码；artifacts 不反向导入生成器。包入口保持轻量，不能因导出聚合间接加载上层模块。`TYPE_CHECKING` 只处理真正的类型需求，不豁免职责方向。生成与绑定协议分别归 codegen、runtime；配对后端描述只关联两者的工厂，不把生成对象带入执行实例。

目标请求描述选择什么目标，目标事实描述实际生成了什么。前者位于 `targets`，可以包含显式后端提供者；后者位于 `artifacts.target`，只包含可保存的事实。请求对象不进入模型层，也不作为恢复已有目标的前置。

## 目录与接口归属

目录相对于 `packages/fly_ruler/python/fly_ruler_core/`。公开入口显式声明顶部 `__all__`；私有实现文件使用下划线，跨职责导入使用绝对路径，同一职责包内使用单点相对导入。数据对象选型与注释规则见 [Python 模块规范](../../python-module-conventions.md)。

```text
model/
  declaration.py            ModelDeclaration
  program.py                ModelProgram
  _identity.py              模型事实身份的统一计算与校验
  layout.py                 ModelLayout、变量空间、状态配对
  analysis.py               后端无关根身份与依赖切片
  initialization.py         显式默认值与完整初始向量
  settings.py               ModelSettings
  assets.py                 只读资产与引用
  resources/
    __init__.py             资源契约入口
    _declarations.py        源资源数学声明
    _prepared.py            准备资源数学表示
  operators.py              算子数学契约
  numeric.py                有类型数值适配
  types.py                  基础领域类型

compiler/
  __init__.py               prepare / compile
  _prepare/
    __init__.py             完整准备流程
    _plan.py                Rust 编译接入与诊断
    _resources.py           资源准备组织
    _interpolation.py       后端无关样条数学准备
  _generation.py            目标生成、缓存决策与发布编排
  _identity.py              阶段身份输入组装
  _cmake.py                 有序配置解析、工具链探测与构建事实
  _native.py                CMake执行、短工作区与构建日志

codegen/
  options.py                CompileOptions / CasadiOptions
  protocols.py              BackendGenerator 生成协议
  resources.py              活资源选择与生成侧视图
  assets.py                 目标活资产选择
  expressions.py            执行切片与表达式访问
  capabilities.py           目标能力
  errors.py                 生成错误
  matrices.py               目标矩阵分析
  python/                   分析、SSA、lowering、生成器与模板
  casadi/                   图、C/native/工程内容与资源布局生成

_numeric/
  casadi.py                 共享插值、样条与线性求解数值/符号内核
  jax.py                    JAX 样条求值与微分内核
  sparse.py                 共享稀疏矩阵数值内核

operators/
  __init__.py               BackendImplementation、register 与显式提供者注册表
  _requirements.py          活调用的目标要求、修订与能力核对
  _binding.py               独立函数快照与后端 Tensor 适配

runtime/
  protocols.py              BackendRuntime / RuntimeOps 执行协议
  loading.py                已发布目标的执行绑定

artifacts/
  __init__.py               open / read_program / read_target / read_project / save
  project.py                SourceProject 与确定工程描述
  target.py                 TargetProgram、描述与执行契约
  optimization.py           固定的逐入口裁切事实
  generation.py             持久化 Block 生成决策
  types.py                  Artifact、ArtifactDraft、文件角色
  manifest.py               文件格式与依赖清单
  reader.py                 轻量只读入口
  store.py                  定位、锁、缓存条目与提交
  _publication.py           暂存、原子发布、闭包复制
  description.py            既有事实的展示投影
  codec.py                  模型程序与目标程序恢复
  _assets.py                数组归档读写
  casadi.py                 CasADi图编码与恢复
```

codegen 中的 Python、CasADi lowering 和模板分别保有实际实现，不为目录对称创建额外的空层。`native.py` 生成源文件，compiler 的 `_native.py` 执行工具链。工程模板生成内容，projects 组织导出，artifacts 发布文件。

`_numeric` 是生成与执行共用的内部数值叶子，不选择目标、不发布文件、不持有运行实例；codegen 的符号追踪接口和 runtime 的公开调用结果各归本层，生成器不构造运行函数容器。

`model` 可以执行模型固有的验证与计算，不是只装 dataclass 的容器。compiler 的阶段函数直接承担转换，不围绕三个交接对象再增加 Manager、Factory 或同义结果包装类。

## 声明选项与内部作用域

用户通过 `api.BuildOptions` 配置构建预算、数组外置阈值和诊断出口（`include_effects`），通过唯一的 `api.build_options` 临时设置顶层构建默认值。选项在每次 build 开始固定；外层配置作用域可以嵌套并恢复，活动声明回调中不切换选项。整树诊断可全开、全关或按组选择。源 IR 保存完整诊断目录，effect 布局只从实际保留的表达式根派生；恢复不重放配置上下文。目标阶段的 `prune_unused` 只选择执行所需的计算，不决定公开诊断布局。

用户配置作用域与内部收集作用域分开：前者只保存不可变选项，后者管理本次声明的数组与异常清理；Rust builder 管理写入位置。模型数值设置和编译操作配置显式传给所属阶段，不并入声明选项。ContextVar 不是拓扑规则系统，也不是模型语义的持久化表示。

## 资源：语义、数学准备与目标布局

资源处理按含义分工，而不是按“原始/派生”简单切分。

| 处理 | 所有者 | 交付 |
| --- | --- | --- |
| Python 数值、维度和规则规范化 | api | 源资源声明与数组快照 |
| 资源数学契约与不变量 | model.resources | 形状、方法、边界策略等定义 |
| 后端无关的数学准备 | compiler.prepare | 准备资源与资产 |
| 执行切片上的活资源选择 | codegen | 本次目标使用的资源集合 |
| 后端专用排列与打包 | 对应 codegen 实现 | 图、系数排列、资源 adapter |
| 数组归档与文件恢复 | artifacts | 保存表示与既有资源事实 |

三次插值的网格、采样值和边界条件是源声明；样条求解得到的规范数学表示属于准备资源；共享节点策略、通道排列、native 初始化数据属于目标布局。数学推导见[查表与自动微分](/guide/modeling/expressions#多维-cubic)。准备算法与目标实现保持相同的数学含义。

源数据用于追溯和显式重新准备；准备结果是生成目标的确定输入。二者具有明确来源关系，不独立修改。源资产与准备资产共用引用及所有权机制，不维护两套全局仓库。完整模型保存不经过目标活根筛选，目标资产筛选不能删除以后生成其他目标需要的模型资产。

## 算子：数学契约与实现生命周期

`model.operators` 表达身份、版本、输入输出和属性约束。独立的 `operators` 包拥有后端实现、工厂、实现修订和能力声明。其 `_requirements.py` 解析或核对目标要求，`_binding.py` 创建独立函数快照及 Tensor 适配器。声明、生成和运行分别使用同一契约，在各自阶段完成检查。

- 声明解析数学契约并写入调用，不把实现函数写进 IR。
- 模型程序保存调用契约与属性，可以在没有提供者实现的环境恢复和展示。
- 重新 lowering 时，生成流程检查目标实现、能力和修订；缺失时明确报告需要的提供者。
- 已保存 CasADi 图可直接支持的派生操作复用图，不为重新查询数学声明而要求原提供者；确需重新 lowering 时才请求实现。
- 运行目标若依赖外部调用，则在执行契约中声明提供者要求；绑定时核对并建立实例拥有的实现快照。

`codegen.protocols.BackendGenerator` 消费 `codegen.options.CompileOptions`；`runtime.protocols` 定义 `BackendRuntime` 与 `RuntimeOps`；`backends.Backend` 只组合生成和执行工厂，不拥有协议实现。

提供者实现不反向依赖 compiler；模型契约不依赖后端数组运行类型。应用显式注册实现，artifact 不自动导入未知模块。

## 编排、存储与身份

### 编排和事务分工

compiler 决定阶段身份、能力要求、缓存策略的阶段含义、生成及构建顺序。artifacts 接收已确定的身份与文件草稿，负责加锁、暂存、清单校验和原子提交。store 不接收 builder，不推导编译器版本，也不调用生成回调。

缓存命中只复用输入契约匹配的阶段结果。只读缓存缺失明确失败；刷新只影响请求的阶段。失败输出与报告由操作上下文管理，不以部分发布目录冒充成功产物。临时工作目录、用户保存目录与缓存内容身份相互独立。

### 身份分层

| 身份 | 覆盖的信息 |
| --- | --- |
| 声明/底层计划身份 | 声明内容、资产引用、相关契约与计划生成版本 |
| 模型程序身份 | 实际计划与规范布局、模型设置、准备资源及其算法版本、源资产与契约 |
| 目标身份 | 模型程序身份、有效生成配置、活提供者修订、生成器及工具链、目标 ABI 条件 |
| 工程身份 | 来源模型或复用图、工程目标、生成设置、资源模式与工程生成实现 |

公开路径到向量位置的实际映射参与相关身份与加载核对，effects 不因容器遍历顺序改变 ABI。相同名称、dt、维度不代表同一数学模型。保存路径、缓存命中、耗时和日志不参与语义身份。

身份计算使用既有内容寻址能力，不在普通访问时重复计算全量文件摘要。字段编码、规范顺序和版本是格式契约，不由每个调用者自行拼接。

native构建请求只通过 `NativeBuildOptions.cmake_args` 描述有序configure argv。compiler的 `_cmake.py` 一次解析库自有控制项、调用方路径基准与环境快照，由CMake执行小型C/C++工程识别实际工具链；同一规范配置交给 `_identity.py` 与 `_native.py`，不分别解释参数。显式脚本内容、有效工具链及完整argv参与目标身份；并发数、日志和流式输出归OperationContext。真实工程构建核对编译器选择，并保存实际CMake配置。`-C`/toolchain可能在探测和真实配置中执行；它们是可信脚本，未展开的外部依赖变化通过refresh处理。artifacts只保存这些请求来源与执行事实，runtime绑定不重新读取脚本或调用构建工具。

### 保存与恢复

模型 codec 保存既有计划编码、设置、描述、准备资源与资产。恢复保留实际布局和数学准备结果，不重新执行声明、不用新算法替换旧资源、不重新选择积分方法。描述与计划的一致性在读取时校验。

目标 codec 恢复来源模型、目标事实、有效配置和文件闭包；读取时校验身份及布局联系，不加载 DLL、不执行生成的 Python，也不创建数值实例。CasADi 图 codec 保存共享函数依赖身份，实际函数加载属于绑定或明确请求的图读取操作。

[产物类型契约](20-artifact-contracts.md)定义清单索引、部署描述与领域对象的交接。统一包入口已加载 Rust 扩展与 NumPy；`open` 后检查拓扑或描述不解码 Rust 计划，也不加载执行后端或提供者。`read_program` 可以解码 Rust 计划；`read_target` 恢复目标事实。`save` 保存对象的完整闭包，不接受当前运行状态。格式不支持或依赖缺失时明确失败，不自动重新编译或切换后端。

## 运行与下游消费

runtime 检查目标环境要求，加载实现并创建独立工作区。数值状态、输入、参数和模型时间由调用方拥有；工作区是执行资源，不是可恢复的仿真 checkpoint。多个绑定实例不共享可写工作区，目标文件与只读资源可以共享。

std、Graph、Plot、模型仓、CLI 和工程导出读取所属阶段的对象：展示拓扑使用轻量 reader，重新生成使用 ModelProgram，执行使用 TargetProgram，日志与控制循环使用运行实例。C++、PX4、ROS2 等工程消费规范模型描述和显式入口契约，不自行猜测布局、dt、默认值或 flow 能力。

公共路径由对象所属模块导出；入口聚合导出同一实现，不提供旧路径兼容 shim。公共签名、数值语义、保存格式或执行契约变化时，调用者、示例、API 文档与相关下游同步调整。

## 架构的行为验收

验收通过交接接口观察实际行为，不通过检查目录名、配置文本或私有函数数量代替。

- 声明结束后修改源数组、释放配置对象、构造另一个声明，再准备第一个声明，结果保持独立。
- 准备不依赖活动 builder 或全局声明载荷；相同声明的不同数值设置具有不同模型程序身份。
- 数值与资源行为在 NumPy、CasADi、JAX、native 及独立 C++ 工程上与解析解或独立基准一致。
- 在新进程中只从路径恢复模型并生成目标，不导入原建模模块；恢复既有目标并绑定不调用生成器或工具链。
- 同名同维度但不同方程、实际布局或资源内容的模型共享缓存，仍分别得到正确目标；真实缓存命中不改变结果。
- 缺少生成提供者只阻止确需该实现的生成操作；缺少运行提供者在相应绑定操作明确失败。
- native 构建后可以绑定执行；源码工程经实际 CMake 构建后按规范布局求值，输出和 effects 的命名值正确。
- 纯读取在不具备编译、数值后端环境时仍可读取所请求的清单事实。

## 相关说明

- [架构与分层](01-architecture.md)：现行实现分层与源码入口。
- [Python 模块规范](../../python-module-conventions.md)：命名、导出、引用、数据对象和注释规则。
