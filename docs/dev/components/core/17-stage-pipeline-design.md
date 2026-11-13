# 按运行阶段组织 core：Torch 撤回与深层整理设计

[系统架构与阶段契约](19-system-architecture.md)定义三个交接对象、数据所有权与模块依赖的目标架构。本章的具体实现入口与早期设计分工分别按其上下文阅读；目标职责以该架构章为准。

本章规定 core 的目标结构、interface 和迁移契约：A 撤回 Torch，B 收敛模型事实，C 集中产物发布，D 分离生成与绑定。它深化[编译、产物与工程导出设计](16-model-artifact-export-design.md)的阶段所有权；模型语义、身份和闭合原则延续该设计，阶段 owner 与生成/绑定合同的结构调整以本章为目标。现行实现仍以[编译链](03-compile-plan.md)、[运行 ABI](10-runtime-abi.md)和[产物格式](11-artifact-lifecycle.md)为准。

## 方向：按生命周期收敛，不按类数量搬文件

目标是让使用者沿 pipeline 找到唯一 owner，让维护者修改一个规则时有 locality，让一个小 interface 对多个调用方产生 leverage。一个 deep module 可以有多个内部文件；减少根目录文件不能以增加薄转发、Manager 或通用 Types 大桶为代价。

保留四种有不同生命周期的对象：ModelProgram 是模型事实，TargetProgram 是确定目标的生成闭包，RuntimeInstance 是绑定后的执行资源，SourceProject 是独立源码工程。优先删除重述相同事实的对象和跨阶段往返，不把这四种对象合成“大模型”。

### 范围

- 支持矩阵收敛到 NumPy、CasADi、JAX、native/native batch、C++ 与 PX4；native 使用 NumPy 宿主数组，不是新增数组后端。
- 允许修改 Python 目录、导入、生成/恢复编排、后端 adapter 合同、产物编解码与发布流程；删除共享生成模板中的 Torch 分支。
- D 必须拆开生成器的 render/restore 和 native build/load，不把调用者转发或仅传递分析声明当作阶段分离。
- 保留其他后端的表达式、积分、SO3、采样时序、导数和资源数学；Rust IR、计划算法、codec 与 FFI 不重写。C++/PX4 模板除 Torch 清理及必要数据传递外不改数学。
- 不引入无 Python 编译引擎、远程 Store、后端插件平台、第二套 IR、仿真 checkpoint 或进程托管。
- 公共 Python 路径发生调整时一次迁移调用者，不保留旧路径 shim；保留的规范 namespace 通过显式导出索引实际实现。

## 使用 pipeline 与阶段产物

```mermaid
flowchart TB
  declaration["声明<br/>PyIrBuilder"] --> prepare["准备<br/>ModelProgram"]
  prepare --> generate["生成与必要构建<br/>TargetProgram"]
  generate --> bind["绑定<br/>RuntimeInstance"]
  bind --> execute["步进<br/>新状态与输出"]
  prepare --> project["导出<br/>SourceProject"]
  generate -. "CasADi 图复用" .-> project
  project --> build["CMake / colcon<br/>C++ 或 ROS 2"]
  prepare -. "保存" .-> saved["保存物"]
  generate -. "保存" .-> saved
  saved --> read["纯读描述 / 恢复模型或目标"]
```

| 阶段 | 输入 → 输出 | 该阶段允许的工作 | 不承担 |
| --- | --- | --- | --- |
| 声明 | Python Block/System → PyIrBuilder | 声明、连接、封口、声明预算、数值资产登记 | 数值仿真、后端工作区 |
| 准备 | builder + ModelSettings → ModelProgram | 现有 Rust 检查/计划，模型描述与资产所有权固定 | 目标 lowering、执行对象、DLL 加载 |
| 生成 | ModelProgram + target + CompileOptions → TargetProgram | lowering、源码/函数图生成，native 必需的构建、发布闭包 | RuntimeInstance、变量视图、执行工作区、加载新扩展 |
| 读取 | 路径 → reader / ModelProgram / TargetProgram | 按所请求对象校验、解码，保存物定位 | 运行生成源码、创建数值 runtime |
| 绑定 | 确定的 TargetProgram → RuntimeInstance | 源码绑定、函数图恢复、扩展加载、数组 adapter、实例工作区 | 改目标、重新生成、重新保存目标 |
| 执行 | t/x/xd/u/p → 新状态、输出、effects | 已绑定函数求值 | 编译、存储、隐式更新时间/状态 |
| 工程导出 | 模型程序或 CasADi 目标 → SourceProject | 生成或复用图、现有源码生成器、工程描述及闭合发布 | CMake/colcon 执行、ROS 生命周期 |

保存不是每次运行的前置，已有目标不经过 prepare/compile。调用方拥有当前 x/xd、输入、参数和时间；RuntimeInstance 不保存仿真 checkpoint。NativeTarget 产生可由 Python 绑定的已构建扩展；CppTarget 产生需另行构建的独立工程。

### 目标使用 interface

以下为整理后的规范调用方式；它把执行绑定从 artifacts namespace 移到 runtime，不增加另一套用户编排器。

```python
from fly_ruler_core import artifacts, compiler, projects, runtime, targets
from fly_ruler_core import CompileOptions, ModelSettings, OperationContext

program = compiler.prepare(
    System.build("Root"),
    settings=ModelSettings(dt=0.02, integrator="rk4"),
)
target = compiler.compile(
    program,
    target=targets.numpy,
    options=CompileOptions(prune_unused=True),
    context=OperationContext(store=cache_dir),
)
model = runtime.bind(target)

artifacts._save(target, output_dir=saved_dir)
restored_target = artifacts._read_target(saved_dir)
restored_model = runtime.bind(restored_target)
```

| Namespace | 规范 interface | 关键合同 |
| --- | --- | --- |
| compiler | prepare、compile | prepare 接受声明，compile 只接受模型程序；不返回临时执行对象 |
| artifacts | open、read_program、read_target、save | open 纯读 JSON；read_target 返回确定目标，不绑定函数；save 不接受 runtime |
| runtime | bind | 接受 TargetProgram 或目标路径；路径分支只调用统一 read_target，再走同一绑定流程 |
| projects | export | 接受 ModelProgram 或 TargetProgram；只有真实可复用的 CasADi 图走复用分支 |

`artifacts.load_runtime` 在调用者迁移后删除，不能留下转发。ArtifactReader 只承担纯读描述、拓扑和清单元数据；模型/目标解码统一由模块级 read_program/read_target 提供，移除 reader 上重复的重型解码入口。读模型程序可以使用现有 `_core` codec；纯 JSON reader 不导入 `_core`、数值后端或 provider。

保留具体目标的类型关联：compile 的内置 target overload 返回 `TargetProgram[RuntimeT]`，bind 接受该对象时返回 RuntimeT；路径恢复返回受支持运行类型的联合，由调用者明确收窄。自定义 Backend 绑定必须匹配保存的名称、选项和真实执行要求，不能借 provider 注入换目标。

## A：完整撤回 Torch adapter

### 删除与保留

整块删除专属 implementation：`runtime/torch.py`、`runtime/torch_batch.py`、std `runtime/env/torch.py`；删除对应 Torch codegen、batch、artifact、env/record 专属测试及 `examples/core/torch_backend.py`。

共享位置按角色剥离，不删除包含其他后端行为的整个文件：

| 位置 | 撤回内容 | 保留内容 |
| --- | --- | --- |
| targets / backends / 类型导出 | TorchTarget、torch 选择项、设备/精度工厂、TorchArray/TorchModel、overload 联合项 | NumPy/CasADi/JAX、自定义 Backend 合同与 native 目标 |
| generator / lowerer / 共享模板 | TORCH 方言、Torch 拼写、设备/精度参数及 Torch 条件块 | 其他方言的表达式、导数、资源、稀疏与时序 |
| operators | Torch implementation 类型、形状/dtype 检查与绑定分支 | 通用数学定义、JVP/VJP/symbolic_ad、实现修订 |
| artifact / provenance | Torch 恢复、指纹输入、仅 Torch 产生的 python_batch | native_batch、通用文件角色和纯读 |
| std / examples / benchmark | Torch 环境、记录类型、Torch 段及 GPU/no_grad/synchronize 路径 | JAX vmap、native batch、宿主记录与非 Torch 实验 |
| 发行与工具 | Torch extras、冗余 all 别名、check-torch/test-torch、当前安装说明与参考生成器登记 | 规范 jax/cuda extras、版本工具、真实非 Torch 验收 |

BatchModel、BatchVariableView、NativeBatchTarget 与固定 `(B,D)` 合同继续服务 native；JAX 向量环境自身使用 vmap。python_batch 的唯一生产路径随 Torch 撤回，但不得由此推导“所有 batch 都可删”。

### 已保存物与依赖

- 受支持清单版本中的旧 Torch 保存物仍可 open/describe/topology；read_target/bind 明确拒绝已撤回的执行目标，不提示安装 Torch，不转 NumPy。
- read_program 恢复的是模型语义，不经 read_target 或绑定，不以原执行目标仍受支持、ABI 匹配为前置；若用户明确指定另一个受支持目标，按新的生成要求处理，不把它作为执行失败的自动 fallback。
- 删除声明依赖后由 uv 重新解析锁文件；JAX CUDA extras 共享的 nvidia 包按依赖可达性保留，不按名称批量删除。
- 不卸载用户其他环境的 Torch，不删除已有产物；当前支持文档和术语随 implementation 切换，历史发布与已完成事项保留过去事实。

### A 的完成条件

所有规范目标、导出和安装入口不再暴露 Torch；运行与生成不再携带 Torch 分支。NumPy/CasADi/JAX 数值与 AD、native batch 保存恢复、环境和记录、纯读与旧 Torch 拒绝均有真实 interface 验收。Torch 退出减少支持组合，不代替保留的 cubic/native/CMake 慢验收。

## B：模型事实、初值与资产的唯一 owner

### 数据对象的职责

| 对象 | 唯一拥有的事实 | 排除项 |
| --- | --- | --- |
| ModelProgram | 现有计划及原始字节/语义键、ModelSettings、ModelDescription、只读源资产映射 | 缓存策略、报告、后端工厂、运行函数 |
| ModelDescription | 名称、执行顺序、变量空间、VariableInfo、状态存储/切空间配对、显式默认标记 | RuntimeOps、DLL、codegen analysis |
| TargetDescription | 确定目标种类、backend/数值选项、batch/资源/浮点/ABI 条件、能力与依赖声明 | 生成器或 runtime factory、当前 provider 注册对象 |
| TargetProgram | ModelProgram、TargetDescription、CompileOptions、生成闭包 Artifact、生成报告 | 已加载执行函数、实例工作区 |
| RuntimeInstance | 对 TargetProgram 的引用、绑定函数、RuntimeOps、变量视图、执行资源 owner | 第二份 NumericalSettings、重建的 provenance、source/analysis 聚合 |

TargetDescription 用来收敛现有 TargetProvenance 与 ArtifactInfo 的目标事实，而不是在原对象之外再加一份。RuntimeInstance 可以强引用 TargetProgram 并间接保留模型程序；它不再另存 raw_plan、生成源码、资产和 `_analysis` 的平行副本。

描述、布局与默认值引用要与调用方的可变容器脱离，内部使用只读映射/tuple，资产按现有快照规则保持只读；不能只包外层 MappingProxy 就允许修改嵌套列表改变模型事实。JSON projection 是独立数据，不是对内部可变对象的直接暴露。静态 RuntimeT 类型关联可以通过 TYPE_CHECKING 引用运行类型，不因此产生运行期导入依赖。

### 设置字段归属

| owner | 字段与规则 |
| --- | --- |
| ModelSettings | dt、integrator、so3_integrator，随模型保存，不被绑定或新生成环境覆盖 |
| CompileOptions | prune_unused 与 CasADi 表示策略，参与实际目标生成身份 |
| target / NativeBuildOptions | batch_size、native num_threads、resource_mode、denormal_mode、build_type、CMake generator/defines 等目标或构建契约；进入相应生成身份 |
| OperationContext | store/cache/verbosity/color，以及从 NativeBuildOptions 移来的 parallel_jobs、build_verbose、stream_output；只管本次执行，不进入数值身份 |

native batch 的 num_threads 是已构建目标的执行配置，不等于 CMake 的 parallel_jobs。NativeBuildOptions 只保留 generator/cmake_defines；verbose 改由 OperationContext.build_verbose 表达，构建输出与报告策略不再藏在目标值里。不新增另一组 BuildExecutionOptions，也不保留旧字段别名。

### 默认值与资产

计划字节、语义键和描述由 prepare/codec 明确提供；ModelProgram 构造不创建 Store、不读取当前目录、不隐式重编码计划或计算生成器指纹。模型描述在准备或恢复时规范化一次，ModelProgram.description 不再反向导入 runtime/model。VariableInfo、VariableSpaceDescription、StatePairInfo 归模型事实 module，runtime 的 VariableView 只消费它们。

只保留一个 host 初值打包实现：按相同布局解析显式默认，其余按现有零填充规则，生成 x/xd/p；JSON projection 和运行视图都调用它。`has_default` 与数值零填充分开，不自行归一化姿态；矩阵、SO3 存储/切空间和 batch 维度不变。不要同时保存三份可独立修改的“默认向量”。

ModelProgram 的资产映射显式拥有内存快照或保存物中的文件来源，可按键读取。复用现有 PayloadRegistry、引用格式与惰性映射的解析/校验，不新建平行注册平台：全局登记只服务声明收集，prepare 固定本模型所需引用，恢复不得通过修改全局 _PAYLOADS 使其他模型偶然可用。

native 绑定只加载默认值与其实际部署资源；读取 TargetProgram 不得为了给它挂回 ModelProgram 而提取全部固定源表。显式重新生成或保存完整 ModelProgram 才请求完整源资产闭包。

### B 的 interface 与删除

- ModelSettings 属于模型程序；CompileOptions 属于目标生成；OperationContext 属于本次操作。删除把它们重新摊平的 NumericalSettings。
- 运行对象的 program/target_program 是只读真实关联；dt、维度等便利属性从该关联派生，不重新存储事实，也不触发 I/O。
- B 先让旧内部容器引用同一模型事实；D 替换生成/绑定消费者后，删除 ModelInspection 的重型聚合及 program_sources/sources 双入口。源码与运行文件由目标 Artifact 查询，优化报告由计划与实际 CompileOptions 派生。
- codec 直接构造规范对象；C 提供 read_target 后，D 的绑定消费者不再使用只运输重复字段的 ModelArchive/ArtifactInfo。
- ModelDescription 与目标描述的 JSON 是同一事实的 projection，不再各自在 runtime、工程和 ROS2 中实现打包。

B 的 seam 是模型事实进入不同阶段的位置。Graph、产物、生成、执行与工程导出共用这一来源；depth 来自规则收敛，不来自增加 dataclass。

## C：产物 module 拥有发布、闭包和缓存事务

### interface 与 implementation

产物 module 吸收当前 compiler、projects、save 和 codegen 工程模块中散落的定位、锁、角色复制、manifest、inventory、覆盖与回滚。阶段调用者提供模型事实、目标配置和真实 emitter；不传内部 kind，不拼 cache 目录，不手工删 MODEL_INFO 规避角色冲突。

只用一份 ArtifactDraft 表达 emitter 写入 staging 后的文件角色、必要生成元数据和诊断；它不包含 RuntimeFunctions、数值 backend 或仿真状态。它是低层后端扩展合同的一部分，由 artifacts.types 规范导出，不是普通用户需要构造的模型对象；目标和工程发布复用这一结构，不为每个后端再定义运输类。

```text
# 内部发布接缝，不是用户编排入口。
publish_target(program, target, options, emit, context) -> (Artifact, CompilationReport)
publish_project(program, target, options, emit, output_dir, overwrite, context,
                *, requirements, source_graph_key) -> (Artifact, CompilationReport)
copy_closed(artifact, output_dir, overwrite) -> Path
```

发布回调接收 `(staging_dir, identity, reporter)`，写真实生成文件并返回 ArtifactDraft；BackendGenerator 的窄 `emit(program, staging_dir, *, options)` 由生成编排调用，不暴露 Store 或提交职责。发布 module 统一写模型描述、判定依赖闭包、计算角色记录和提交；compiler 构造 TargetProgram，projects 构造 SourceProject。filesystem 是当前具体 adapter，不增加远程 StorageProtocol 或 fake filesystem 平台。

Artifact 是已验证文件闭包的句柄，持有必要的临时 workspace lease；TargetProgram 和绑定后的实例通过引用它延长文件寿命。持久 Store 不因对象释放而删除；无 store 时临时 workspace 的 lease 不早于最后实际使用者释放；复用现有平台模块/清理合同，不为回收路径强行卸载仍在使用的扩展。发布期间的 staging 不是可返回的最终路径。

### 一次发布的事务

1. 从模型语义、目标配置、CompileOptions、实际活算子实现、生成器/模板契约确定查找身份；只读查询并校验命中物。
2. 未命中或需 refresh 时获取同身份锁，在锁内重新检查；在同文件系统 staging 中运行 emitter。
3. 验证文件角色、相对路径、闭包与数值描述的一致性，形成唯一 manifest 与工程 inventory。
4. 完成发布再替换最终位置；出错保留旧产物与用户目录。清理 staging 不吞掉原始生成/构建诊断。
5. 返回最终 Artifact 和明确的缓存/生成报告，不返回 staging 句柄。

现有 building 与 staged_output 的原子替换实现归并为一个真实提交原语；缓存发布和用户输出分别选择覆盖策略，共用异常恢复 implementation。缓存合同只使用 reuse/refresh/readonly，删除 off/rebuild 的内部映射；无 store 表示临时 lease，不表示关闭内容身份。

| 情形 | 约定行为 |
| --- | --- |
| reuse 命中 | 验证后复用；不得重新绑定 runtime 来确认可用 |
| reuse 的可重建 cache 损坏 | 在锁内从可信输入重新生成；记录 miss/损坏原因，不保留错误命中 |
| refresh | 明确重建该操作管理的阶段并原子替换，能修复损坏中间物 |
| readonly | 不写 Store、不触发生成或构建；可将完整命中闭包复制到交付目录或临时 lease，必要阶段缺失/损坏则报错 |
| 输入保存物损坏 | 报错；不猜来源、不从陌生缓存补齐、不改写输入 |
| 输出冲突 | 未允许 overwrite 时保留用户文件并报错；允许时完成新树后再替换 |

### 身份、完整性与文件角色

复用现有语义键和编译器指纹机制，不引入用户可见的新缓存层。规范 IR、默认值、布局、资产内容、数值设置、CompileOptions、目标数值配置和活 provider 修订决定身份；日志、颜色、并发数、输出位置不决定模型身份。裁掉的 provider 修订不污染活程序身份。

原始 plan 字节用于 codec 与完整性，计划语义身份来自既有规范 IR 和编译器契约，不能把无序 CBOR 的重编码顺序当数学变化。JSON 写入保持规范键序；文件角色的完整性校验独立保存，README 中的位置提示不改变工程语义键。

根 kind 对 MODEL_INFO 有唯一解释。项目发布由本次 projection 产生工程描述，携带 ModelProgram 的完整源闭包与实际部署文件，不依赖“复制完整 CasADi runtime 再删一个角色”的绕行。模型源资产与 native 派生部署资源按不同角色登记；inventory 覆盖真实工程树。复用图的来源键、选项与实现要求保留为可核 provenance。

外层 schema 7、layout 2 和现有 Rust plan codec 是本设计的格式基线。内部对象重排不自动改变保存格式；若 implementation 确需改变字段意义，应先更新格式契约与版本处理，再生成新保存物，不靠静默容错承接旧语义。

C 的 locality 是发布规则只有一处；leverage 是 compiler、工程导出与独立保存都不必学习锁和 stage。codegen 中仍可保留数值文件生成，但不再拥有 Store、cache 命中或用户目录提交。

## D：生成与绑定单向分离

### 生成不再借运行对象运输数据

保留一个生成结果 seam：emitter 返回 ArtifactDraft，产物 module 发布 TargetProgram。删除 `_ProgramBuild`、`_NativeBuild` 和“runtime → save_model → target”的运输路径；不能用临时 RuntimeInstance 改名为 GenerationSession 继续同一绕行。

| 目标 | 生成阶段 | 绑定阶段 |
| --- | --- | --- |
| NumPy / JAX | 分析与渲染源码、记录生成要求；不执行生成模块来获得数值函数 | 执行已存源码、按实际需要绑定 provider、构造 RuntimeFunctions |
| CasADi | 构造符号函数图并序列化，保留表示选择与生成快照 | 恢复保存图，构造数值调用适配和 SX/MX 视图 |
| native / native batch | 使用既有图 lowering、C/包装代码与工具链，构建扩展文件；不 load_native_functions | 校验 ABI/资源，加载扩展，创建每实例工作区，使用 NumPy 宿主数组 |

CasADi 构图属于生成，允许执行符号构图代码和 provider 工厂；它不等于创建数值运行 instance。禁止的是生成阶段创建执行工作区、加载新 native 模块或运行仿真步，不是禁止编译时使用 CasADi。

### 后端 adapter 合同

保留 Backend 作为生成与执行两个真实 adapter 的配对描述，但 RuntimeInstance 不持有含 codegen factory 的 Backend。拆分现有 BackendGenerator 的 emit 与 restore：生成侧只 emit；执行侧的 runtime adapter 负责已存目标绑定及 RuntimeOps。自定义 Backend 的两侧一起迁移，不保留旧 restore shim。

RuntimeOps 保持变量视图所需的窄数组合同；绑定能力由执行 adapter 提供，不把文件存储、生成器或新插件注册平台塞进数组协议。

| 内部合同 | 输入与返回 | 唯一责任 |
| --- | --- | --- |
| BackendGenerator.emit | 模型程序、目标、CompileOptions、staging → ArtifactDraft | 生成文件；不恢复数值执行对象 |
| 执行 adapter.bind | 确定目标 → BoundProgram | 恢复该目标的函数与执行资源；不生成文件 |
| RuntimeOps | 原生数组 → 数组/宿主值 | 构造、shape 与转换；不承担 artifact 定位 |

Backend 继续配对生成 factory 与执行 factory；执行 factory 返回 BackendRuntime，提供 bind 与数组操作，变量视图只依赖其中的 RuntimeOps。BackendGenerator、BackendRuntime、ArtifactDraft、BoundProgram 分别从 codegen.protocols、runtime.protocols、artifacts.types、runtime.bound 导入；配对描述及内置后端从 backends 导入，不再聚合重复的扩展入口。两个 factory 的类型关联保持同一 ArrayT，运行实例只保存已构造的执行 adapter，不保存 Backend 的生成 factory。

复用原 BackendProgram 为仅绑定阶段使用的 BoundProgram，承载函数与必要执行 owner；删除旧 BackendProgram，不保留两份并行结构。CasADi 符号图是生成实现的数据，不再通过数值 RuntimeInstance 暴露给工程生成器。

CasADi 图的文件 codec 与共享图数据合同归 artifacts 的专用 codec，复用现有 persistence implementation 并保留共享图身份与 SX/MX 选择；具体动作才导入 CasADi。生成器写图、导出器读图、执行 adapter 读图共用该 codec，runtime 不为恢复函数反向导入生成器或调用 lowering。数值调用适配留在 runtime，不放回图数据合同。

### 唯一绑定流程

`runtime.bind` 的路径分支先 read_target，然后与对象分支走相同流程：校验确定目标的运行要求 → 选择匹配 adapter → 恢复函数/资源 → 从共同描述构造变量视图 → 构造实例并关联原 TargetProgram。不得冷编译、换设备/目标、隐式转换或自动导入声明/provider 模块。

绑定保留现有 native 资源、workspace 与线程浮点合同，至少保证不同 bind 结果不共享可变工作区；不因整理新增全局线程池或锁。默认值和 host 转换保持数组形状、精度、所有权与 AD 含义。

保留 direct discrete_fn、continuous_fn、flow_fn、constrain_fn、observe_fn、变量视图与 to_numpy 作为普通使用 surface。RuntimeFunctions 仅作为后端扩展合同的函数承载，随 BoundProgram 提供规范扩展导出，不同时要求普通用户学习一套 functions 间接入口。program/target_program 只返回既有关联，删除 target_from_runtime 及任何访问属性时生成、保存目标的行为。

### 工程导出与 CLI

- 从 ModelProgram 导出：直接取得生成阶段的 CasADi 图材料，调用现有 C++/PX4 emitter，不创建 RuntimeInstance。
- 从 CasADi TargetProgram 导出：读取保存图与分析声明；没有活资源/非空 literal 重 lowering 时不请求历史 provider，需要重 lowering 时仍校验实际生成能力。
- NumPy/JAX/native 目标作为导出输入时，从其 ModelProgram 明确进行工程所需生成；不假装这些目标都含可直接发射的 CasADi 图。
- ROS2 CLI 对已保存 CasADi 目标使用 read_target→export，不再 bind→target_program→export；其他输入 read_program→export。
- 连续、离散、约束、物理流与采样语义不重命名；C++ flow、静态 dt、默认初始化方法属于独立模板扩展；阶段整理只保留并声明真实已生成的出口。

D 的 seam 是“目标已生成、尚未绑定”。删除临时 runtime 后，生成、缓存命中、运行恢复与工程导出分别有清楚 locality；不新增总揽各阶段的 PipelineManager。

## 目标目录与迁移表

```text
fly_ruler_core/
├── __init__.py                 # 规范 namespace 与三设置类型的显式索引
├── targets.py                  # 规范目标值，不含生成/加载 implementation
├── backends.py                 # Backend 配对与内置 adapter 选择
├── operation.py                # OperationContext、事件与报告
├── _filesystem.py              # 现有具体路径/文件操作，不是通用 utils
├── api/                       # 声明；types 与统一声明选项 归此
├── model/                     # 程序、描述、初值、模型资产与算子
├── compiler/                  # prepare、generate、生成 options
├── artifacts/                 # reader、codec、publication、store、文件角色
├── runtime/                   # bind、instance、variable、native batch、adapter
├── codegen/                   # 既有 lowering/模板；拆 emit 与绑定调用
├── projects.py                # 工程导出与 SourceProject，不造空包
├── integrator/
├── _core.pyi
└── py.typed
```

目录是 owner 的实现布局，不是新增公共层数。model namespace 只索引轻量事实，不主动导入 payloads/operators/numeric 的数值实现；runtime namespace 不在 root import 时创建 adapter；具体数组与插件按相应阶段显式消费。

| 当前根文件或聚合 | 目标归属与处理 |
| --- | --- |
| `__init__.py` | 保留规范入口索引，不承载业务、不动态补旧属性 |
| `basic.py` | model/types：已有领域枚举/别名，不汇总所有类 |
| `modeling_types.py` | api/types：声明句柄；不使纯读入口导入 Rust |
| `compilation.py` | api/_build：声明预算，不与目标生成 options 混同 |
| `numeric.py` | model/numeric：数值序列与宿主转换；移除对运行 adapter 的反向依赖，NumPy adapter 复用宿主转换规则，数学与拷贝行为保持 |
| `program.py` | model/program：ModelProgram / TargetProgram 与事实引用 |
| `settings.py` | ModelSettings→model；CompileOptions→codegen/options；OperationContext→operation |
| `casadi_options.py` | codegen/options；保留真实 CasADi 表示选择 |
| `progress.py` | operation：事件/报告与本次呈现设置 |
| `ops.py` | model/operators 保存数学契约，operators 保存提供者注册、修订、能力与绑定；不为每个定义拆文件 |
| `assets.py` | model/assets：独立源资产与显式解析；声明收集归 api，归档存储归 artifacts |
| `backends.py` | 保留真实后端配对，不挂在运行实例上；删除 Torch 工厂 |
| `jax_runtime.py` | runtime 的显式 JAX 配置入口，仍在导入 JAX 前生效 |
| `_paths.py` | `_filesystem.py`；保留具体平台语义，迁移所有直接 import |
| `targets.py`、`projects.py` | 保留用途清楚的 root module；NativeBuildOptions 的执行字段归 operation，不为清空根目录增加转发包 |
| `runtime/instance.py` | 事实移 model，数值实例移 runtime/instance；Torch 子类删除，CasADi/native 真实差异保留 |
| `artifacts/__init__.py`、`codec.py`、`_publication.py` | namespace 只索引；角色/句柄归 types，解码归 codec，保存/发布机制归 _publication，阶段编排归 compiler/projects，绑定归 runtime |
| `compiler/__init__.py`、`_identity.py`、`_generation.py`、`_native.py` | namespace 索引，prepare 与 generation 分离；不在 prepare 中借生成器格式化诊断 |
| `codegen/casadi/persistence.py` 与 runtime 中的图/函数集合混合类型 | 图 codec 与共享图合同归 artifacts 专用 codec，数值调用适配归 runtime；不复制图序列化或重新 lowering |

### 删除而不是搬家的对象

| 当前对象/路径 | 目标处理 |
| --- | --- |
| TorchModel、TorchTarget、Torch runtime/batch/env | A 删除整个支持路径 |
| NumericalSettings | B 删除；引用 ModelSettings / CompileOptions / 目标事实 |
| ModelInspection | B 固定共同事实，D 删除重型聚合；事实、文件、生成分析各有 owner |
| TargetProvenance + ArtifactInfo 的重复目标字段 | 收敛到 TargetProgram 的 TargetDescription，不再在 runtime 重存 |
| ModelArchive | C 提供规范 read_target，D 迁移绑定后删除重复运输对象 |
| `_ProgramBuild`、`_NativeBuild` | ArtifactDraft 与发布结果取代跨阶段数据运输 |
| BackendProgram | D 替换为绑定侧 BoundProgram，生成结果不含执行函数 |
| CodegenProject | emitter 返回 ArtifactDraft，公共结果只保留 SourceProject |
| target_from_runtime、保存临时 runtime 的 save_model | D 删除；关联目标是绑定的前置，不是属性访问时补造 |

## 下游与版本处理

每个阶段包含让直接调用者继续可用的迁移；最终清点不是把前几阶段留下的旧 shim 收集起来。std env/trim/linearize/Recorder、Graph/Plot、四模型、ROS2、core/std 教学与基准、模型脚手架、文档生成器及类型用例均按实际调用更新。PX4/proto/stick/viz 没有受影响调用时只记录盘点，不制造修改。

导入到 model、runtime、compiler 的新归属和 bind/read_target 的规范调用一次切换；全部现行文档/示例与生成参考同步。Torch 的当前术语在撤回 implementation 后退役，批量视图术语保留 native 含义；历史工作与发布说明不改写。包版本由既有工具统一处理，正式最低依赖属于发行操作，不手工猜版本。

Graph 继续精确路径纯读，Plot 继续消费记录，遵守[Plot Python runtime 决策](../../../adr/0001-plot-python-runtime.md)。不移动其前端或改变呈现职责。

## 顺序、依赖与验收

```text
A → B → C → D → 下游与独立安装 → 最终验收
    └──────→ D
```

D 同时消费 B 的模型事实与 C 的发布合同；先完成它们，再移除临时运行对象。

B/C 可以保留尚未迁移的现有私有运输结构，但只引用共同事实，不新建并行事实源或公开兼容入口。D 必须替换其消费者并完成删除；不能把这些过渡结构包上新名字后作为最终实现。各阶段 owner 同时修复直接调用者，最终下游验收不用于长期容忍中间阶段的红灯。

| 阶段 | 交付 interface | 主要行为验收 |
| --- | --- | --- |
| A | 无 Torch 的支持矩阵与明确拒绝 | NumPy/CasADi/JAX 数值/AD、native batch、旧 Torch 纯读/拒绝、锁文件依赖可达性 |
| B | 独立模型描述、唯一初值、显式资产 | JSON 初值与运行缓冲一致，非零默认与 SO3/shape 正确，多模型不靠全局恢复污染，native 不提取无关固定表 |
| C | 规范 read_target 与集中发布 | 并发同身份、失败保旧、覆盖冲突、readonly 无写/无生成、refresh 修复、同名不同动力学不碰撞 |
| D | emit→TargetProgram→bind→RuntimeInstance | 生成时阻断执行 runtime/新扩展加载仍产出目标，绑定后多步数值正确；native 每实例工作区和原线程合同保持 |
| 下游 | 规范入口在真实调用者消费 | 模型冻结轨迹、std 环境/记录、纯读 Graph、CLI 无原 provider 导出、独立 wheel 安装 |
| 收口 | 有证据的阶段单向性与删除清单 | 无反向物化或双轨对象；生成参考与源码一致；适用窄验收和项目门禁通过 |

验证以 interface 行为为主：真实保存/搬迁、删除原缓存与声明模块、新进程、CMake 数值、资源与实现修订、可用环境中的后端轨迹和 AD。依赖方向用阻断导入/加载及真实产物消费验证，不重新建立源码字符串、路径枚举或配置快照测试。

沿用 smoke 与显式慢验收分组。共享模板改动跑剩余后端的数值/AD，绑定改动跑资源/workspace/batch，发布改动跑事务/闭包/真实工程；同一候选的有效全组不反复执行，缺 CUDA/MSVC/PX4/设备条件按明确环境报告。Rust 活根发现等独立数学缺陷不借目录整理掩盖或静默绕过。
