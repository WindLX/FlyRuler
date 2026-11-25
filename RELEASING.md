# 发布说明

本仓库用 GitHub Actions 发布 `fly-ruler`：推送 `v*.*.*` 形式的标签即触发 `.github/workflows/build-wheels.yml`，构建包含 Graph/Plot/Docs 网页的 Python wheel 与 sdist，上传 PyPI 并创建 GitHub Release。日常 main 提交和 PR 由 `.github/workflows/check-workspace.yml` 按改动范围做轻量检查。完整数值与工程回归在本地 `just pre-commit` 完成；发布工作流核验同一提交已有成功的普通 push CI，不再为 tag 重跑全量工作区测试。最终 wheel、sdist 仍在发布构建中验收。

四个模型、工具包与 Godot 可视化不随本发行发布，各自有独立入口。ROS 2 SDK 独立发布；Studio 已退役。它们不进入 Python wheel 或 sdist。

## 0.3.7 发行内容

- `fr.effect(..., group=...)` 支持按组声明诊断；构建时选组可裁掉专属计算，模型推进和输出时序保持不变。
- C++ 工程提供 `Model::effect_catalog()`；Graph 右侧检视面板显示诊断组、公开路径及保留状态。
- Docs、Graph 和 Plot 默认在服务就绪后打印实际地址；Python 可用 `print_url=False` 关闭，`fr-docs` 和 `fr-graph` 可用 `--no-print-url`。
- 本版手动发布 Linux x86_64（manylinux 2.28）、Windows AMD64 wheel 和 sdist；Windows 仅做交叉构建、归档与 PE 检查。

## 0.3.6 发行内容

- Graph、Plot 和 Docs 在启用 `print_url` 时，服务就绪后输出实际访问地址；`fr-graph` 和 `fr-docs` 可用 `--print-url`，适用于无桌面的环境。默认行为不变。
- 修复带外置资源的 C++ 工程重复定义 miniz 宏的问题，生成工程可在将编译警告视为错误时构建。
- 手动发行 Linux x86_64（manylinux 2.28）、Windows AMD64 wheel 和 sdist；Windows 采用交叉构建和 PE 检查。

## 0.3.5 发行内容

- 新增顶层声明选项 `BuildOptions(include_effects=False)`：部署模型可去掉所有诊断出口及其专属计算，控制输出依赖的共享表达式保留。默认仍记录所有 effect，无须修改原模型。用法见[关闭诊断出口](docs/guide/delivery/compile-options.md#关闭诊断出口)。
- 手动发行 Linux x86_64（manylinux 2.28）、Windows AMD64 wheel 与 sdist。Windows 使用交叉构建和 PE 检查，不做虚拟机验收。

## 0.3.4 发行内容

[GitHub Release](https://github.com/WindLX/FlyRuler/releases/tag/v0.3.4) 与 [PyPI](https://pypi.org/project/fly-ruler/0.3.4/) 提供 Linux x86_64（manylinux 2.28）、Windows AMD64 wheel 与 sdist。Linux wheel 与 sdist 重建安装均完成运行验收；Windows 完成包库存与 PE 检查，未运行虚拟机。

- 产物的轻量清单索引、模型恢复、目标绑定与工程导出共用类型化契约。必填字段缺失、拼错或类型错误时，读取对应契约会报错；目标执行契约损坏时仍可只恢复模型并重新编译。迁移旧产物应从模型源重新生成。
- Graph 和示例从已解析的部署描述读取模型布局与目标信息。修复非有限默认值的保存与 NumPy 目标绑定。
- 离线文档新增「模型与集成」导航，支持直接查阅各飞行器、proto、fly_stick 与 ROS 2 手册。ROS 2 工具仍独立于 fly-ruler 发行。
- quad、F-16、GTM、FLEXOP 与 ROS 2 的独立锁文件已更新到 PyPI 的 0.3.4。

## 0.3.3 发行内容

本版本手动发布 Linux x86_64（manylinux 2.28）、Windows x86_64 wheel 与 sdist，采用本地 pre-commit 门禁，不启动 Actions。Windows 采用交叉构建与 PE/归档验收，不要求虚拟机运行。

- C++ 工程按完整内容身份隔离公共头路径、Model 及支持类型、C 内核、资源加载器、miniz 和嵌入资源符号。同名、同布局的不同模型可在同一进程正确链接和执行。
- SourceProject 格式为版本 4，新增 `description.cpp`，明确公共头、限定模型类型、构造方式和 C 符号前缀；`library_target`、`smoke_target`、PX4 `module_target` 分别描述数学库、验收程序与部署模块。公共模型头可由 `ArtifactFile.CPP_HEADER` 定位。
- 每个实例拥有独立计算工作区；不同实例可并行，同一实例串行。状态、输入、参数、时间及输出缓冲由调用方持有。
- 外置资源从 `ArtifactFile.NATIVE_RESOURCES` 获取并显式传给构造函数；CMake 不复制公共 NPZ 文件名。资源方式记录实际 `none/embedded/external_npz`，资源/vendor 的 C 源码也参与生成身份。
- 同步 native 发射器、C++/PX4 README、用户/开发/API 文档和下游消费方式；保留真实多模型链接、资源校验、多实例并发及搬迁恢复验收。

### 从 0.3.2 升级

旧源码工程须重新导出。通过 `artifacts.read_project(path)` 恢复工程，从 `description.cpp.header/model_type/constructor` 和 `description.library_target` 获取消费接口，不再使用固定全局模型类或从显示名拼接库名。CMake 引入工程的 `cmake/model.cmake`；应用可生成自己的短类型别名，core 不提供旧接口兼容。PX4 在模块目录提供同一数学库入口，命令模块名仍须在固件内唯一。

## 0.3.2 发行内容

本版本采用本地门禁和手动 GitHub/PyPI 发行，不触发 Actions。发行附件为 Linux x86_64（manylinux 2.28）、Windows x86_64 wheel 与 sdist；Windows 采用交叉构建与归档、PE 检查，不执行 Windows 宿主或虚拟机运行验收。

- 模型准备事实归属 `ModelProgram`；目标与运行实例通过上游对象组合传递模型设置、布局和优化信息，避免重复保存事实。
- `SourceProject` 成为可保存、恢复和搬迁的正式交付对象；保存闭包包含生成源码、资源及执行契约，不依赖原声明脚本或编译器对象。
- C++ 工程统一提供模型设置（含 `dt`）、变量布局、默认值初始化及 `continuous`、`constrain`、`discrete`、`flow`、可选 `observe` 接口。公开执行入口只使用带长度的 `Buffer` / `ConstBuffer`，不保留裸指针重载。
- 内嵌资源和无资源模型直接构造；外置 NPZ 资源模型必须显式传入资源包路径，构造完成即具备有效初值，不再提供延迟加载标签。
- CasADi 执行入口统一保存在一个共享函数图中；native 运行只创建独立工作区，删除旧模块级运行回退。清理重复模型描述、旧接口与兼容测试，并更新生成工程 README 和用户/API 文档。
- PX4 单步入口使用当前缓冲区接口；持续周期运行仍由应用任务调度和 uORB 集成负责。

### 从 0.3.1 升级

旧模型、目标和源码工程保存物须从声明或模型源重新生成，不手工迁移清单。C++ 调用方改用容器或显式 `Buffer` / `ConstBuffer`，外置资源通过构造函数传入路径，模型步长从生成的设置接口读取；Python 使用 `artifacts.read_project` 恢复已保存源码工程。下游模型与 ROS2 的依赖升级到 0.3.2 后，同步重新导出 native 工程。

## 0.3.1 发行内容

本版本采用本地门禁和手动 GitHub/PyPI 发行，不触发 Actions。发行附件为 Linux x86_64（manylinux 2.28）、Windows x86_64 wheel 与 sdist；Windows 采用交叉构建与包库存、PE 检查，不执行 Windows 宿主或虚拟机运行验收。

- 统一用户入口为 `import fly_ruler_core as fr`：声明函数、数学与资源命名空间、声明选项直接从包根使用；编译、目标、运行、产物与工程交付保留 `fr.compiler`、`fr.targets`、`fr.runtime`、`fr.artifacts`、`fr.projects` 命名空间。
- 保留声明所属的 `fr.api` 公开入口，包根引用同一对象，不新增包装函数。统一入口默认加载 Rust 扩展与 NumPy；可选后端仍在需要时加载，读取产物和生成代码不创建运行实例。
- 声明统一使用 `fr.effect`，运行结果的 `effects` 向量及 C++ ABI 保持不变。
- 修复 Graph 状态/参数默认值将内联数组的存储对象显示成 JSON 的问题。Graph/Plot 共享卡片直接显示内联数值，短向量单行展示，超过 12 个元素的数组可由短预览展开完整数值，外置数组仍显示摘要。
- 同步标准库、模型、教学脚本与文档的顶层入口写法；API 根页面链接到所属公开模块的详细契约，避免重复展开或无效锚点。

### 从 0.3.0 升级

用户代码可将 `from fly_ruler_core import api as fr` 改为 `import fly_ruler_core as fr`，随后在同一命名空间使用声明与各执行阶段。新入口写法需要 0.3.1；使用该写法的下游同步更新依赖与锁文件。Graph/Plot 修复随包内网页分发，升级后重新启动阅读或图形服务，并刷新浏览器页面。

## 0.3.0 发行内容

本版本采用本地门禁和手动 GitHub 发行，不触发 Actions。目标为 Linux x86_64（manylinux 2.28）、Windows x86_64 wheel 与 sdist；Windows 采用交叉构建与包库存校验，不要求 Windows 虚拟机或宿主运行核验。

- 进一步收口声明、模型准备、目标生成与运行绑定：`System.build` 交付独立 `ModelDeclaration`，数值准备和目标产物各自持有资源与执行契约，算子数学定义与提供者注册分离。
- 声明预算与资产阈值统一为 `BuildOptions` / `build_options`；内部积分器不再作为用户构造入口，方法仍由 `ModelSettings` 选择。
- 用带名字和元数据的 `fr.effect` 取代 `fr.effects`；effects 顺序、布局身份与保存恢复保持一致。
- native 构建选项集中到 `NativeBuildOptions`，支持有序 `cmake_args`，模型数值设置与构建参数分离。
- 新增统一发行的 `fly_ruler_docs` 与 `fr-docs`，安装后即可浏览随包携带的同版本文档；无需源码仓库、Node 或自行部署。
- 文档维护工具使用独立 `docs/` 工程和 `fr-docs-dev`，与阅读服务分离；站点资源进入同一 wheel/sdist，同时保留独立静态站点。
- 学习入口按快速上手、深度指南、示例、API、术语与错误参照组织；首课只用 NumPy 即可运行、修改增益并查看曲线。
- 错误参照区分 Python 稳定错误码、Rust 模型检查诊断和普通异常，提供实际失败与修复脚本；API 继续由公开面和源码 docstring 生成。
- 修复归档检查器将内置文档示例页误判为开发源码的问题，保留开发源码与缓存的排除检查。
- native 显式 toolchain 参数优先于环境默认值，避免 CMake 内部 try_compile 被未选中的环境 toolchain 干扰。

### 从 0.2.0 迁移

旧 `fr.effects` 调用改为逐项 `fr.effect("name", expression, unit=..., description=...)`。通过 `compiler.prepare(System.build(...), settings=...)` 准备模型，避免直接传递旧 builder 或依赖内部模块路径。声明选项使用 `BuildOptions`，native 工具链选项使用 `NativeBuildOptions`。升级后重新生成旧编译目标，尤其是缺少 effects 布局身份的目标；保留原声明与资源，不手工修改缓存清单或重排诊断数组。

## 0.2.0 发行内容

本次因 Actions 额度不足采用本地门禁发布，仅提供 Linux x86_64（manylinux 2.28）、Windows x86_64 wheel 与 sdist。Windows 使用交叉构建和包库存校验，不执行 Windows 虚拟机或宿主运行核验；不提供 macOS/arm64 产物。

### 编译、产物与执行按阶段分离

- `compiler.prepare` 将声明与 `ModelSettings` 固定为后端无关的 `ModelProgram`；`compiler.compile` 接收目标与 `CompileOptions`，生成闭合的 `TargetProgram`；`runtime.bind` 独立加载目标并创建执行实例。删除 `Compiler`、`CompilerSpec` 及旧根导出，不提供兼容转发。
- `artifacts.open` 轻量读取描述与拓扑，`read_program` 恢复模型供再次生成，`read_target` 恢复既有目标；`save` 原子保存完整依赖闭包。接收方可以从保存路径恢复，不依赖原声明脚本或编译器对象；保存物不是仿真状态 checkpoint。
- `projects.export` 独立导出 C++/PX4 工程，统一提供模型设置、变量布局、初始化数据与生成/运行需求描述。已有 CasADi 目标在满足图复用条件时无需历史算子提供者即可导出。
- 模型事实归 `model/`，准备与生成归 `compiler/`，闭包、缓存和发布归 `artifacts/`，数值绑定与工作区归 `runtime/`。`OperationContext` 管理本次操作的存储、诊断和构建调度，不作为模型设置恢复。

### 支持范围与修复

- 撤回 Torch 的目标、适配器、生成分支、可选依赖与示例；保留 NumPy、CasADi、JAX、native/native batch 和 C++/PX4。受支持清单版本中的旧 Torch 保存物可纯读检查，执行明确拒绝。
- 修复用户算子仅出现在连续导数、离散更新或约束时的活调用发现遗漏；真正的死分支仍可裁去，不要求无关提供者。保留冷生成的裁切告警，缓存命中不重复发出。原生目标恢复拒绝缺失或非法的 `denormal_mode`，不猜测保存目标的浮点策略。
- 同步 std、Graph/Plot、三个共享模型、GTM 与 ROS2 的阶段接口，清理仅检查配置文本的测试，保留数值、保存恢复和真实工程构建验收。GTM 和 ROS2 仍是独立仓，不随 fly-ruler wheel 分发。
- Graph/Plot 网页、类型声明和 codegen 模板继续随同一个 wheel/sdist 交付；外层 manifest 为 schema 7 / layout 2，计划 metadata 为 9，Rust plan envelope 为 11。旧公共产物须从声明重新生成，不迁移或删除用户旧缓存。

迁移入口见[编译与后端](docs/guide/concepts/compilation.md)、[产物生命周期](docs/dev/components/core/11-artifact-lifecycle.md)与[阶段化架构](docs/dev/components/core/17-stage-pipeline-design.md)。GTM 使用公开的 `fly-ruler>=0.2.0`，独立维护其发行依赖和锁文件。

## 0.1.7 发行内容

- 单位换算支持 Python 标量、规则数值 Sequence、NumPy/JAX/CasADi 原生数组及 Signal；普通序列转为 float64 NumPy 数组，原生对象保持后端、形状与微分语义。核心接口使用明确类型，第三方边界集中转换，禁止符号值或混合后端藏在普通数值序列中。
- 新增 `fly_ruler_std.libs.coordinates.ned_vel_to_flight_path`，统一用 NED 地速计算正爬升 gamma 与从北向东的 chi。四元数/旋转矩阵刚体共同调用该入口；gamma 的水平速度保持 epsilon=1e-3 m/s 的平滑正则化。
- 删除名称和坐标意义不符的 `body_vel_to_flight_path`；原调用方先将 BODY-FRD 速度旋转到 NED，再调用新函数。气流角继续使用 `body_vel_to_aero`，不与地速航迹角混用。
- 本次按用户选择进行本地手动发布：Linux x86_64（manylinux 2.28）、Windows x86_64 wheel 与 sdist。Graph/Plot 网页仍随包分发，无独立工具附件；其他平台不在本次范围。Windows 沿用交叉构建及包库存检查，本次不运行 Windows 宿主验收。

单位契约见[单位与求解器](docs/dev/components/std/04-libs-solvers.md)，坐标与航迹角见[物理约定](docs/dev/components/std/10-physics-conventions.md)。GTM 模型与其初始化、配平、手柄/Proto 适配不随 fly-ruler wheel 发布，按模型自己的仓库和依赖管理。

## 0.1.6 发行内容

### Python 内统一 Graph 与 Plot

- Graph 迁入 `fly_ruler_std.runtime.graph`，可用 `graph.serve(model)` 或后台 `graph.start(model)` 查看模型；保留 `fr-graph` 命令及编译产物查看入口。Plot 迁入 `fly_ruler_std.runtime.plot`，用 `View → Panel → line()` 显式构造多面板曲线，并支持一般数值 XY、标记、阶梯线、左右轴和横轴联动。
- 数据读取、筛选与计算留在 Python，浏览器只编辑已登记曲线的呈现。Plot 的 `Presentation` 可导出为 Python 配置，并通过 `view.apply()` 复用布局、颜色、样式和坐标轴；多个标签页各自维护呈现，不改写 Python 中的数据或脚本。
- `Panel.record_line()` 可直接读取内存 Recorder 或 Loader，按完整记录列名和 batch 选择曲线；`Recorder.get_dataframe()` 无需先落盘，Loader 的完整列读取无需模型，已有模型辅助路径解析仍使用 `model=`。
- Graph/Plot 共用 Starlette/Uvicorn 的嵌入式网页生命周期和资源准备器。两套网页同时进入 wheel/sdist，最终用户无需 Node 或 Deno；Plot 用二进制 XY、保留极值的概览和原始样本查询比较大数据，不排序或插值一般 XY 轨迹。

### 数值与 native 执行

- cubic 资源插值新增 `extrapolation="linear"`：表内保留 not-a-knot C² 样条，表外沿边界切线延拓，跨数据边界为 C¹，多轴越界保留张量积混合项。默认 `extrapolation="polynomial"` 与 `method="linear"` 的原有行为不变。
- 新编译的 native/native_batch 产物按模型实例隔离可变执行工作区，扩展代码和固定只读资源仍可共享。五个数值入口在纯计算区释放 GIL，同实例跨入口串行，不同实例可并行。再次从同一 artifact 加载会创建独立实例；旧二进制不会自动获得此能力，需从声明重新编译。
- CMake 构建设置新增 `stream_output`，默认将 configure/build 输出逐行转发到 Python stdout，同时保留完整日志；设为 `False` 可关闭转发，不改变缓存身份。

### 升级与删除项

- Graph/Plot 不再分发独立二进制或安装器；Graph CLI 保留，Plot 的 `fr-plot` CLI、Deno 后端、前端数据选择、TypeScript 脚本编辑/执行、Matplotlib 导出、文件监听和旧工作区已删除，不提供旧启动协议兼容层。原 Plot 用户需改为运行 Python 分析脚本，再调用 `plot.serve(view)`。
- Studio 方案退役，历史记录保留；工作区移除 `fly_ruler_rl` 算法包及相应安装/CI 入口。四个模型、proto、PX4、stick、ROS2 和 Godot 仍按各自范围管理，不随本次 `fly-ruler` 升级版本。
- `fly-ruler`、Rust crate 与 Graph/Plot 前端版本统一为 0.1.6。本次因 Actions 额度不足，经用户授权采用本地门禁发布，仅提供 Linux x86_64（manylinux 2.28）、Windows x86_64 wheel 和 sdist；不提供 macOS、arm64 或独立工具资产。Linux 最终 wheel 完成 manylinux 2.28 及隔离运行验收；Windows wheel 为交叉构建，本次不执行 Windows 宿主运行验收。

使用与迁移见 [Graph](docs/guide/observe/graph.md)、[Plot](docs/guide/observe/plot.md)、[记录与回读](docs/examples/record-trajectories.md)、[资源插值](docs/guide/modeling/expressions.md)和 [native 实例并发](docs/guide/delivery/artifacts.md)。

## 0.1.5 发行内容

- Windows native 的文件/资源复制、缓存、扩展加载及归档恢复统一处理长路径，无需开启系统长路径策略；CMake/MSVC 仍使用短工作区，扩展只发布一次。
- 缓存采用 `v2/<模型分组>/<kind>/<完整内容键>` 的并列布局，减少路径深度。构建失败保留已有缓存及诊断日志；新编译不自动迁移或删除旧缓存，首次 `reuse` 可冷构建，`readonly` 缺少 v2 时明确报未命中，只接受 schema 6 / layout_version 2，旧缓存及旧归档须从模型声明重新编译。
- native、native_batch、C++ 支持显式 `denormal_mode="flush_to_zero"`：支持的 x86_64 目标在实际计算线程临时启用 FTZ/DAZ，返回时恢复调用方控制位。默认 `inherit` 保持原行为；归档恢复非默认策略时使用相同 target。
- Python 包与工具统一为 0.1.5。本次只发布 Linux x86_64（manylinux 2.28）与 Windows x86_64 的 Python 包和 Graph/Plot 独立程序，不含 ROS2、Studio、FLEXOP 或两个安装脚本。

Windows 显式 `store=None` 的 DLL 临时目录清理告警仍按 IM-224 跟踪；显式持久缓存不受此项影响。路径和缓存迁移说明见[代码生成与资源部署](docs/guide/delivery/artifacts.md)，浮点策略见[编译策略](docs/guide/delivery/compile-options.md)。

## 0.1.4 发行内容

- CasADi 支持确定性的 Block SX/MX 策略，保留混合图与共享积分内核；native/C++/PX4 复用按依赖组织的 C 编译单元。
- 矩阵统一通过 `fr.math.matrix`、`fr.resource.matrix_table` 与普通矩阵运算声明，固定数据自动提取稀疏结构；旧 `sparse_pattern` / `sparse_matvec` 接口已删除。一维 linear 直接查询原节点，CasADi 静态通道在查询前预排，保留非线性调度的高阶导数。
- 数值字面量、默认值与资源共用资产登记和载荷策略。CasADi 派生目标支持 C++ 加载外置 NPZ 或原始数据只读链接；native/native_batch/C++ 默认外置，PX4 默认内嵌，避免把大表写成 C 数值初始化器。
- 新增 `observe_fn(t,x,xd,u,p)` 纯观测入口，贯通 NumPy/CasADi/JAX/Torch、native/batch、C++/PX4 导出和归档恢复；仅求输出依赖，不执行无关动力学、更新与 effects。
- native 一维 linear 固定矩阵表乘向量自动使用分块两节点乘积，不物化整张查询矩阵；保留查询、右端项和运行参数的高阶 AD。
- Windows native 修复 MSVC 宏冲突、长路径构建和扩展加载，外置/内嵌、scalar/batch 均有真实 Windows VM 验收入口。
- std 将固定 `StateSpace` 与调度 `LPVStateSpace` 分开，连续与离散组件均输出状态，并统一固定矩阵声明。
- Python 包与统一工具版本源为 0.1.4。本次本地发布覆盖 Linux x86_64（manylinux 2.28）与 Windows x86_64；ROS2、Studio、FLEXOP 和两个安装脚本不进入发行资产。

Windows 显式使用 `store=None` 时，退出可能因 `.pyd` 仍被加载而输出临时目录清理告警，模型计算不受影响；显式持久缓存不走该清理路径。

使用与迁移见[矩阵与表达式](docs/guide/modeling/expressions.md)、[编译策略](docs/guide/delivery/compile-options.md)、[代码生成与资源部署](docs/guide/delivery/artifacts.md)和[状态空间](docs/guide/analysis/linear-systems.md)。

## 0.1.3 发行内容

- 表达式体以共享 DAG 保存，声明、查询分析、规范化与 artifact 持久化复用共享子图，减少重复构图、序列化和加载开销。
- `BuildLimits` 按实际 DAG 可达节点、依赖深度与累计新建节点设置声明预算；最终 IR 保留总量独立核对同一上限。阶段诊断沿用编译报告，进程内存限额由应用环境管理。
- 离散更新支持 `fr.next_step(..., sample_at="start" | "end")`；默认 `end` 保留原有时序。
- Python 包与 Graph/Plot 统一为 0.1.3。FLEXOP 是独立 Git/Python 工程，不进入本仓提交、uv 工作区或发行产物；ROS2 与 Studio 保持实验状态，不发布。

数学与接口见[声明预算指南](docs/guide/delivery/compile-budget.md)和[共享 DAG 原理](docs/dev/components/core/15-compilation-resources.md)。

## 0.1.2 发行内容

- core 的 `fr.resource.interpolator(..., method="cubic")` 支持固定规则网格的多维、多输出、非等距 not-a-knot C² 张量积三次样条，统一各后端的值、坐标导数与首末片外推。
- 紧凑系数沿用现有 payload/artifact，资源准备聚合到 `codegen/resources.py`；CasADi/native 使用 MX 与批量局部读取，JAX 使用局部切片和可嵌套的解析 JVP。默认 linear 行为保留。
- 数学、嵌套 AD 与规模测量见 [backend lowering](docs/dev/components/core/09-backend-lowering.md) 和 [插值基准](docs/dev/components/core/13-interpolation-benchmarks.md)。Graph/Plot 与 Python 包同步为 0.1.2。

工作区 GTM 可显式选择 cubic，并公开无状态 `EngineLoads` 供连续反馈组合；GTM 仍独立于 `fly-ruler` 的发行，默认气动插值保持 linear。

## 一、改版本号

版本号只有一处入口：

```bash
cd packages/fly_ruler
just set-version 0.2.0
```

`scripts/version.py set` 同步 Python 包元数据、Rust crate、Rust/uv 锁文件和 Graph/Plot 的 package.json。可用 `--dry-run` 只列文件，`--no-locks` 跳过两个锁文件。

改完按脚本提示刷新锁文件（`cargo metadata --manifest-path rust/Cargo.toml`、`uv lock`、`cd graph && pnpm install --lockfile-only`、`cd plot && pnpm install --lockfile-only`），再跑：

```bash
cd packages/fly_ruler && just check
just version          # 只读盘点全部版本来源与工具版本
just check-versions   # 仓库根目录，汇总 fly-ruler、proto、fly_stick 三包
```

`just check` 里的 `_check-version` 与发布工作流的 tag 校验调用同一个脚本，所以本地一致即 tag 一致。

## 二、本地门禁

发布前在本地跑完整核对；远程 CI 不替代这些回归：

```bash
just pre-commit
just check-versions
```

本机也可以先构建一次 wheel 观察产物：

```bash
cd packages/fly_ruler && just build
```

独立文档产物位于 `docs/.vitepress/dist/`；包内 `_static/` 是同一构建的完整副本。API 更新和漂移检查应在构建前显式完成，打包不会生成参考页。sdist 内含已构建网页，解包重建 wheel 不需要 Node 或根文档工程，仍需 Rust 工具链。发布前记录压缩与安装大小，并检查 PyPI 当前单文件及项目总额度；不通过删除旧版本作为默认处理方式。 PyPI 当前默认单文件上限为 100 MB，组织所有项目为 200 MB；项目实际上限与剩余总额度由发布操作者在设置页确认，见[官方存储限制](https://docs.pypi.org/project-management/storage-limits/)。比较的是上传归档的实际文件大小，安装展开大小另行记录。

产物落在仓库根 `dist/`。`just build` 使用本机工具链，Maturin 根据产物实际依赖选择兼容标签；本机可能生成 `manylinux_2_34`。`just _verify-wheel <wheel>` 使用 `--profile local --python 3.12 --installer uv`，隔离验收安装、加载及功能，并记录实际 GLIBC 符号要求和检查缺失动态库，不把本机产物当作正式发布候选。

正式发布使用 `tests/release/verify_wheel.py --profile release`（默认模式），Linux 扩展引用的 GLIBC 符号必须不高于 2.28。CI 显式选择此模式，并在 manylinux 2.28 容器内构建：`manylinux_2_28` 承诺支持 GLIBC 2.28 及以上系统，`abi3` 只描述 Python ABI，不能代替系统动态库兼容性。引用 GLIBC 2.34 的扩展可以在较新本机正常运行，却不能履行 2.28 的发布承诺；详见 [PyPA 平台标签规范](https://packaging.python.org/en/latest/specifications/platform-compatibility-tags/#manylinux)。需要本地复现发布 wheel 时，在 `quay.io/pypa/manylinux_2_28_x86_64` 镜像内跑同样的 Maturin 参数。验收报告的 `verification_profile` 与 `maximum_glibc_allowed` 明确区分两种结果；本机验收成功不表示发布兼容性验收成功。

早期 Linux 候选的隔离安装验收保留在 `packages/fly_ruler/build/reports/python-release-final/final-evidence.json`。正式发布须验收当前版本的最终产物，按平台记录构建与运行结果；历史报告不代表当前候选或其他平台已通过。

### 无 Actions 额度时的本地发布

本地发布仍先执行完整 `just pre-commit` 和 `just check-versions`。Linux wheel 在 manylinux 2.28 容器中构建，Windows wheel 可交叉编译或在 Windows VM 构建；两者均使用 `tests/release/verify_wheel.py --profile release` 验收最终文件，Linux 追加 `verify_manylinux.py`。`verify_sdist.py` 核对 sdist。Graph/Plot/Docs 网页构建后供各平台 wheel 与 sdist 收录；本地在包目录执行 `just build-graph build-plot build-docs`，不再准备独立工具归档。

Linux 主机已有 `cargo-xwin` 与匹配 SDK/CRT 时，可通过 PyO3 生成导入库来构建 Windows wheel，无需 Windows Python 解释器。先准备三套网页，再在根目录运行：

```bash
uv run --no-sync maturin build --release --locked \
  --target x86_64-pc-windows-msvc --features pyo3/generate-import-lib \
  --manifest-path packages/fly_ruler/rust/Cargo.toml --out dist/v0.3.7
```

`generate-import-lib` 是本次交叉构建选项，不改变默认运行依赖。Windows 包在 Linux 上只做归档、平台标签和 PE 库检查；Linux 安装结果不能代替 Windows 运行证据。

v0.1.4、v0.1.5、v0.1.6、v0.1.7、v0.2.0、v0.3.0、v0.3.1、v0.3.2、v0.3.3、v0.3.4、v0.3.5、v0.3.6 与 v0.3.7 经用户授权以本地门禁替代普通远程 CI，不启动 Actions；对应提交使用 `[skip ci]`，工作流排除了这些版本的标签推送。后续版本默认先通过同一提交的普通 CI；若需改走本地正式发布，另行取得用户授权。使用本机已配置的凭据上传经核对的 wheel/sdist：uv 上传配置使用 `uv publish`，`.pypirc` 配置使用 `twine upload --repository pypi`；由对应工具直接读取凭据。再通过 `gh release create` 上传同一批 Python 包文件。不读取或复制凭据内容，不重新上传其他版本，不移动已公开的标签。发行状态与可定位的验证证据在 Itemark 记录中维护。

## 三、打标签

```bash
git tag -a v0.1.6 -m "v0.1.6"
git push origin v0.1.6
```

先推送发行提交到 main，等待该 SHA 的普通 CI 成功，再推送标签；发布门禁通过 GitHub Actions API 核验精确提交。标签必须与全部版本来源一致，否则 `version` job 会在其他 job 启动前失败。`fly-ruler` 的 tag 形如 `v0.1.6`，其中版本号不含前缀 `v`。

### 发布前干跑（不发布）

`build-wheels.yml` 也支持 `workflow_dispatch`：填 `version`（形如 `v0.1.6`）与可选的 `platforms`（如 `windows-x86_64,macos-x86_64`，留空表示全部），就能在不重指 tag 的前提下只跑构建与校验。干跑会跳过 `workspace` 作业（该作业仅核验普通 CI 结果），`publish-pypi` 与 `github-release` 在默认干跑中不执行。若要恢复尚未上传的标签，使用第八节的显式发布入口。

## 四、一次性配置

- PyPI：项目 `fly-ruler` 配置 Trusted Publishing（OIDC），授权仓库 `WindLX/FlyRuler`、工作流 `build-wheels.yml`、Environment `pypi`；仓库侧需要存在同名 `pypi` Environment。`publish-pypi` job 已声明 `id-token: write`，不使用长期令牌，也不需要 `PYPI_API_TOKEN` 之类的 secret。
- GitHub Release：`github-release` job 使用工作流自带的 `GITHUB_TOKEN`（`permissions: contents: write`），无需额外 secret。
- 三个文档来源子模块 `models/fr_gtm`、`packages/fly_ruler_proto`、`packages/fly_stick` 的初始化由 `check-workspace.yml` 显式执行，发布前确认它们指向预期提交。

## 五、产物清单

| 产物 | 内容 |
| --- | --- |
| Python wheel ×5 | `fly_ruler-<版本>-cp39-abi3-<平台>.whl`，含 `fly_ruler_core`、`fly_ruler_std`、`fly_ruler_docs`、`py.typed`、类型声明、全部 codegen 模板、Graph/Plot/Docs 网页及 fr-graph/fr-docs Python CLI；Plot 通过 Python API 使用 |
| sdist | `fly_ruler-<版本>.tar.gz`，内容由 `tests/release/verify_sdist.py` 校验 |

Graph/Plot/Docs 网页随 Python 包分发，不提供独立工具包或安装器；独立 Docs 静态站点保存在 web-assets 作业的 docs-site artifact。手动发行同样只上传上表中的包文件。

wheel 覆盖五个平台：`linux-x86_64`、`linux-arm64`、`macos-x86_64`、`macos-arm64`、`windows-x86_64`；Linux 两个平台在 manylinux 2.28 容器内构建。

## 六、job 依赖

`workspace`（核验同一 SHA 的普通 push CI 已成功）与 `version`（tag 与全部版本来源比对）并行；两者通过后执行 `web-assets`（按固定 gitlink 取得文档来源，共用 Graph/Plot/Docs 网页）→ 并行的 `python-wheel`、`python-sdist` → `publish-pypi` → `github-release`。wheel 构建后立即在干净环境用 CPython 3.12 + uv 跑 `tests/release/verify_wheel.py`（每个平台一组安装验收，不重复 pip/uv 与三个 Python 版本的组合），Linux 追加 `tests/release/verify_manylinux.py`；任何一步失败都不会进入上传与发布。普通 CI 使用依赖缓存，按 Python、Rust、toolkit、docs 范围运行；Itemark 记录改动只运行版本及 CI 范围回归，避免再次执行仿真测试。

## 七、发布后核对

确认 PyPI 的 `fly-ruler` 版本页出现新版本，GitHub Release 里本次目标平台的 wheel 与 sdist 齐全，且两者均收录 Graph/Plot/Docs 网页，且没有 `install-graph.sh` 或 `install-plot.sh` 附件。已发布的版本号不能修改，PyPI 不接受覆盖同名文件；发现缺陷时提升版本重新发布。

## 八、恢复尚未上传的发行

如果标签源码已经正确，但发行验收工具有缺陷，先修正验收工具、完成本地回归并推送 main，等待轻量 CI 成功。不要删除或重指发行标签；通过 `build-wheels.yml` 的 `workflow_dispatch` 指定 `version=vX.Y.Z`、`publish=true`、`platforms` 留空来恢复。产品源码仍从既有标签检出，wheel 验收器从本次工作流提交单独检出；门禁要求标签提交和验收工具提交都已有成功的普通 CI。

此入口只用于尚未上传的发行；若 PyPI 已有该版本，则使用新版本号，不重复上传。默认 `publish=false` 仍是纯干跑。
