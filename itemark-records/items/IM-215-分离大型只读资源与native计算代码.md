---
id: IM-215
kind: work
group: core
title: 分离大型只读资源与native计算代码
status: in_progress
completion_note: ''
completion_evidence: ''
---

## 目标

将大型固定只读资源与CasADi派生目标的计算代码分离，降低大数组C初始化器导致的源码解析、编译时间及峰值内存。范围仅为native/native_batch、独立C++、PX4；普通CasADi/JAX/NumPy/Torch的资源存储和运行方式不因本单改变。

2026-10-16用户选择两种部署模式：external_npz，外置压缩NPZ且全部由C++加载；embedded，无外部资源文件依赖，资源进入程序的只读数据段。撤下此前“外置NPY＋Python加载/绑定”的首选建议，不引入第三种公开部署模式。两模式共用资源布局与内核绑定，不各写一套数学。

2026-10-16用户已批准定稿：external_npz由C++一次性加载；embedded采用原始数据只读链接。native/native_batch/Cpp默认external_npz，Px4默认embedded。定稿后用户进一步授权实施，先推进与其他聊天低冲突的部分；不创建分支、提交或发布。
2026-10-16 后续授权扩展到统一数值声明入口、三个default的归一化与校验、共享资产清单和native派生打包；普通后端公开求值契约保持。可变矩阵sparse语义独立保留待办。

## 验收

1. 对覆盖的大型linear节点表、cubic系数及必要只读索引，两模式生成的C均不包含与大表规模同比增长的数值初始化器。内嵌不能退化为xxd/十六进制C数组或巨大字符串。小型算法常量无需一并外置；范围/策略通过真实成本确定，不拿声明1024元素阈值代替目标策略。
2. 两模式、旧路径逐值及AD对拍，覆盖多维linear混合高阶、cubic、内部查询q(x)、节点/外推和稀疏消费；不改变端口/状态/参数布局，用户p及其默认值不得误变成固定资源。
3. external_npz由C++完成初始化读取、解压、格式/布局核对和缓冲所有权，Python native不先用NumPy加载同一运行资源再交给C++。两模式热执行无逐tick文件操作、解压、结构扫描或大表复制，native批量和不同模型交错执行正确。
4. embedded最终运行交付无需旁路NPZ/NPY/BIN数据文件；只读资源不放.text，不放运行期可变全局指针。目标字节序、数值类型、对齐和内存可访问性明确；PX4须检查实际flash/RAM/启动及链接映射，不能凭桌面只读段推断MCU零RAM或可容纳大表。
5. 外置压缩包及内嵌构建资源均复用现有artifact身份、文件角色和校验机制，记录模式、资源布局/实现版本；bundle、工程导出、搬迁恢复包含必要内容。外置加载不隐含允许任意替换表或热换资源，数据仍须匹配模型归档身份。
6. 公开模型调用保持；必要的内部数据输入、生成C函数/with_mem/资源ABI变化须显式设计版本并同步全部wrapper。普通CasADi和其他后端、旧模型入口/归档沿用现有契约，不增加新注册或加载参数前提。
7. 固定同数据、dtype、Release/O3和数学输入，实测C生成/峰值RSS、源码与资源/对象体积、编译链接/峰值RSS、初始化时间/峰值RSS、热执行重复系列。Windows/Linux真实构建与搬迁验收；PX4具备目标环境后实测，否则标清未验收项。

## 当前事实与证据

- packages/fly_ruler/python/fly_ruler_core/payloads.py：大于1024元素的支持载荷外置为引用，assets.npz由np.savez_compressed写出；这一层减少声明IR/JSON体积，不是native运行时资源绑定。
- codegen/casadi/units.py::emit_c_units：CasADi先生成combined.c，再规划数据/函数单元；大数组独立为data_*.c仍会经过C编译器。拆分单位与只读共享不能消除数值文本解析。
- codegen/casadi/templates/cubic/body.c.jinja2：fr_coef以static const数组进入模板，随后可共享提取。
- compiler/model_loading.py和program_loading.py：用户参数默认值从归档payload恢复；native通过p缓冲传入，必须继续可变，不能混同固定表。
- 本地合成导出探针/tmp/fr-native-data-probe-U7AUfJ：9×160固定表与40×40参数默认值均外置到NPZ；实际C生成const casadi_real casadi_c1[1440]含表值，参数默认值未进入C。仅做C++源码导出核查，未据此声称native加载或性能验收通过。

## 定稿架构：两种交付共用只读资源视图

编译期从既有ResourceCatalog准备固定资源及后端消费布局（含IM-211静态预排）。native专用lowering把大表表示为内部只读资源依赖，不再作为CasADi常量/C字面量；同一描述交给两种部署adapter。只改文件保存方式而不改图/模板数据来源，仍会重新生成大常量，不算完成。

两模式共用“资源视图＋生命周期”接口：external_npz视图由C++持有解压后的只读数组；embedded视图来自链接后的原始只读数据块。计算内核只接收稳定指针及确定布局，不调用文件/ZIP解析。工作区继续实例/线程隔离，资源可以共享不可变数据，不使用切换当前模型的可变全局表地址。

canonical CasADi图及查询/状态/输入的AD语义保持；native专用图增加内部资源依赖，不能停止查询的链式导数，不能把固定表塞入用户p。linear符号实现和cubic模板都必须走这条数据输入链；先用小切片证明C生成不重新内嵌，再扩展保存/转换和全部目标。内部资源输入会影响低层生成C接口，不预先承诺原with_mem参数表完全不变。

C++公共加载module只暴露初始化/绑定/释放所需接口，NPZ解析细节留在adapter；Python只要求扩展加载包并开始计算，不再装载/传递表数组。已有Python artifact inspection可能仍读取原assets.npz，需要区分诊断/归档恢复与实际native数据所有权，避免无意重复长期持有两份大型运行资源。

## 已确认模式与取舍

| 形式 | 初始化 | 长期数据所在 | 结论 |
| --- | --- | --- | --- |
| external_npz | C++读文件、解压一次并绑定 | 拥有所有权的对齐只读缓冲 | 用户确认的外置路线；保留压缩NPZ，不增加外置NPY |
| embedded：压缩NPZ直接嵌入 | C++从程序内存解析/解压一次 | 程序里留压缩包，RAM持有解压数组 | 无外部文件且复用解析器，但不是直接从flash/只读段计算，启动RAM成本对PX4不利 |
| embedded：原始对齐数据直接链接 | 构建期准备，启动时绑定视图 | 目标只读数据段，可具备直接读取条件 | 已确认内嵌形式；不链接ZIP/解压代码，避免压缩包＋解压副本 |
| embedded：数值/字节转C数组 | C/C++编译器解析全部字面量 | 二进制只读数据 | 排除：重新引入本单要消除的编译成本 |

仅交付external_npz和embedded两种模式；embedded固定使用原始对齐数据只读链接，不提供压缩NPZ内嵌、不增加embedded_compressed、layout或内核选择开关。两模式保持相同系数顺序和资源视图。

配置放在四种派生target上，共用resource_mode: Literal["external_npz", "embedded"]字段，不放CompilerSpec/CasadiOptions或仅native有的NativeBuildOptions。默认native/native_batch/Cpp为external_npz，Px4为embedded。无相应工具链/文件系统支持的显式选择给出明确能力错误，不静默改模式。

外置模式只交付当前模型活资源的后端消费布局，不能直接把含参数默认值等全部系统assets.npz当运行表包。数学数据的权威来源仍是原system artifact，目标NPZ是受版本与身份约束的派生产物。NPZ内部本来含NPY头，C++读取它不等于新增用户NPY文件接口。

实现NPZ加载优先评估成熟库而非手写ZIP/DEFLATE。cnpy是MIT的C++候选、文档示例需链接zlib；是否直接采用须用现有numpy writer实际产物核对ZIP64/NPY头、dtype/字节序、顺序、错误处理与buffer对齐/所有权。也可采用成熟ZIP reader加有限数值NPY读取adapter；未选定依赖，不把库名当验收结果。依赖应随生成工程或可重建依赖清单交付，不要求用户另装Python，不在运行时下载；内嵌原始数据构建不链接该解析器。

C++读取代替了“Python加载表再跨绑定传入”的初始化步骤；Python正常调用native函数的边界仍在。不能据此宣称热执行必然提速，热路径同一资源视图下应分别测量。

## 与其他工单的关系

[[IM-211]]减少插值与重排，[[IM-214]]负责逻辑矩阵及自动稀疏结构；本单负责固定数据如何进入native可执行程序。压缩nnz与避免C常量是两项正交收益，分别验收，214不等待本单。复用[[IM-212]]的资源分析、统一恢复与C发射组织，不建立第二套资源或缓存系统；工单实施时协调相同资源/lowering写区的单一所有者。

不改fr_flexop、不提交受限飞机数据、不更换积分器/算法或降低优化等级；不引入通用动态参数/热换表平台，不强制Linux系统调用或进程限制，不新增通用插件和无关哈希门禁。

## 执行顺序

1. 在现有ResourceCatalog及native转换中定义只读布局与内部资源ABI，增加四种target的resource_mode及已批准默认；模式/布局版本进入既有缓存身份。IM-214独立实施，不等待本单。
2. 小型linear/cubic贯通内部资源依赖与共享视图，核对with_mem和native内部ABI；对同输入完成两模式值/AD对拍，证明C里不再有大表初始化器。
3. C++外置NPZ加载与Linux原始数据链接分别验收，再完成Windows构建adapter；保存/搬迁、数据错配、生命周期、多模型及batch并发一并检查。
4. 按实际PX4工具链/board验收内嵌链接映射、启动和运行，无真实环境不称已验收。公开大表比较两模式与旧C常量编译内存、启动和热执行，确定内部大小策略。
5. 同步user/dev/api及两模式示例，完成适用门禁并交付性能原始系列；等待用户审阅，不自动提交/发布。

## 官方依据

- https://numpy.org/doc/stable/reference/generated/numpy.savez_compressed.html ：compressed NPZ是ZIP_DEFLATED容器、条目为NPY；解析器在初始化工作。
- https://github.com/rogersce/cnpy ：MIT C++ NPY/NPZ reader候选，README使用-lz；此处仅选型证据，尚未验证其处理本项目全部实际格式。
- https://sourceware.org/binutils/docs/as/Incbin.html ：.incbin直接包含字节，不自动对齐。
- https://sourceware.org/binutils/docs/binutils/objcopy.html ：binary输入可生成目标对象，示例将.data重命名为带readonly标记的.rodata；具体目标格式/架构由工具链决定。
- https://learn.microsoft.com/en-us/windows/win32/menurc/rcdata-resource ：RCDATA支持二进制进入可执行文件；DWORD起始对齐，块内不自动补齐。

## 当前下一步

统一数值入口/default、资产清单与native两种部署已交付；Windows/MSVC实际构建、scalar/batch×两资源模式及搬迁恢复已由[[IM-218]]完成，相关修复提交4f48fcf。[[IM-221]]进一步补齐纯观测及native矩阵表乘积融合。当前仅PX4需具体board/toolchain，核对linker map、flash/RAM和启动运行后才能完成整单验收；保持in_progress。可变矩阵sparse按用户决定暂不实施，不是本阶段验收项。

## 内嵌形式与平台实现

内嵌链路：准备好的只读数组→按目标dtype/字节序/对齐打包构建期原始数据块→目标对象/资源段→链接→只读资源视图。生成少量描述/偏移/尺寸，不输出成千上万数字初始化器；构建中间文件与用户最终部署文件区分，embedded“无NPZ”指运行交付不依赖旁路数据文件，不要求删除现有可恢复system artifact的assets.npz。

GNU/ELF及适用交叉工具链可用汇编.incbin（显式对齐）或目标objcopy把原始数据转只读对象；objcopy默认binary段为.data，必须明确readonly段、对齐、符号可见性及链接保留，使用目标工具链而非硬编码主机ELF格式。CMake追踪数据输入、对象和链接依赖，表变化必须重建正确产物；普通链接/strip/LTO和段垃圾回收后仍须验证资源有效。

Windows/MSVC需独立COFF/资源adapter，不能照抄GNU汇编。RCDATA可以把二进制装进EXE/DLL，但官方只保证DWORD起始边界，不自动保证double或所需向量对齐，不能直接强转后宣称跨平台零拷贝。实施时优先验证目标COFF只读对象/链接对齐；若采用RCDATA且无法保证直接访问条件，明确选择一次性对齐复制并记录内存代价，不把此成本藏为静默fallback。

PX4按实际board和链接脚本决定只读段落入flash还是加载至RAM，检查空间预算与直接读取条件；容量不够时明确报告，不自动压缩、降精度或改用户表。目标资源空间开销是模型部署约束，不是“使用内嵌即可解决RAM”的保证。

## 实施切片与交付证据

- A：资源依赖和内部ABI。小型linear/cubic经两模式生成C，证明大表不再写成数值初始化器；值、查询JVP/HVP及旧p修改回归通过。交付ABI版本、布局与所有权说明。
- B：external_npz。选定并固定成熟依赖/许可证，覆盖numpy当前writer的ZIP64、NPY头、dtype/顺序/字节序；C++初始化读取一次，缺失/截断/错模型拒绝。Python扩展与独立C++实际新进程搬迁加载。
- C：embedded。Linux和Windows目标对象分别验证只读属性/对齐/链接保留；去除所有旁路数据后仍实际运行。资源变化正确触发对象和最终链接重建。内嵌不链接NPZ解压代码、不在启动解压大表。
- D：batch/多实例和PX4。并发交错使用不同数据、共享只读资源但不共享可变工作区；PX4检查实际board map、flash/RAM和启动。未具备Windows/PX4环境时列明受阻验收及下一负责操作，不用Linux代替。
- E：性能与文档。公开固定种子大表；旧路径及两模式各自至少三次冷构建系列、初始化内存/时间和预热后同步热执行；同Release/O3、同输入输出，单独报告C生成和C编译的峰值RSS。更新user/dev/api和外置/无旁路文件两例，运行相关Rust/core/示例/发行与根检查。

只读数据必须在第一次数值调用前完成校验/绑定；构造失败不留下可求值半模型。读取资源出错时由初始化入口返回明确错误，不使用旧进程缓存或另一模式继续。现有artifact校验满足身份完整性，不另设平行哈希门禁。

## 2026-10-16 实现与验证

2026-10-16：实现native资源ABI/layout v1、四target模式/default、活资源独立lowering、C++ miniz 3.1.0初始化加载及ELF/COFF binary-to-object规则，资源文件角色/身份/归档/搬迁和按需源资产诊断；交付user/dev/api与两模式可执行示例。

关键实现证据：codegen/casadi/native_resources.py、native_lowering.py及templates/native_resources/。稀疏native直接消费原CSR紧凑通道，普通CasADi仍用CSC，避免把CasADi稀疏结构重新编成大索引初始化器。进一步发现force_canonical会仅为资源输入生成百万项稀疏描述；ABI v1改用compact sparsity、关闭不兼容的mem.h便利表，保留raw eval/work及旧ABI0完整契约。连续动态切片生成局部指针偏移，第一轴权重收缩；值和AD均不重嵌表。

最终相关回归112项通过（资源、native flow、native codegen、编译单元及矩阵），artifact/target/默认值/示例113项通过、3项显式native示例默认跳过；另以--native实际运行教学脚本，两模式结果相同。新增资源flow/约束/历史/RK4内部q(x)及修改p的scalar/batch两模式4项通过；core ruff/strict mypy通过，Rust库228项通过。docs check、图示、26个教学脚本与API漂移通过。测试证据源在packages/fly_ruler/tests/core/test_native_resources.py及既有回归。

公开性能原始系列：packages/fly_ruler/benchmarks/compilation/2026-10-16-native-resources-{linear,cubic}-{initial,final}.json，脚本native_resources.py。每模式三个新进程、Release/O3、两任务、无fast-math，最终系列测量期间未并行本任务的测试/构建。26节点×32768通道linear：旧C常量/外置/内嵌的C生成中位数1.0315/0.0087/0.0079s，C源码21.332/0.018/0.018MB，最大C编译进程310.6/48.4/48.1MiB，热调用22.52/21.57/22.55µs；完整冷准备/构建5.67/5.12/4.90s。完整CMake仍约4.6–4.7s，wrapper占主导。外置增加一次性解压成本；内嵌仍有CasADi默认零缓冲，扩展体积13.90MB对比旧7.34MB，不能据此声称整体内存/二进制下降。初始linear热执行约2倍退化原始结果保留，最终内核消除此退化。

本机Linux的两种adapter实际离线CMake构建、搬迁、删除原工程后运行通过；缺失/损坏/格式/dtype/shape/模型身份错配拒绝；embedded只读64字节对齐、无ZIP reader符号；新进程native恢复未在Python解压运行表；batch多线程与两个不同资源模型交错正确。Windows规则已实现但未真实构建，PX4只完成导出/能力检查，缺少具体board/toolchain。
最终根级just check-packages check-models check-toolkit check-docs全通过；另跑docs图示与26个正式引用教学脚本、API漂移通过。最后新增的4项资源动力学/约束/历史/flow回归也通过，相关Python总计229通过、3默认跳过；所有本轮编译/测试进程已结束。

## 2026-10-16 默认零缓冲优化

2026-10-16 续：用户授权继续消除CasADi默认零缓冲，并暂缓Windows/PX4实机验收。

根因：CasADi的Input::generate在复制消除时输出arg[i] ? arg[i] : casadi_zeros；CodeGenerator::zeros按最大输入长度生成只读零数组，即使初始化只有{0.}仍占完整对象体积。采用现有C AST发射边界的资源ABI特化，不关闭复制消除、不转入BSS、不引入逐次表复制：从原Function及递归依赖的输入符号识别native_resources，删除该输入的空指针零值分支，公开eval入口未绑定时返回非零；普通输入仍可传空指针取零，剩余零表按普通输入所需长度收缩，无引用时删除。旧ABI0和原生CasADi发射保持原样。实现：packages/fly_ruler/python/fly_ruler_core/codegen/casadi/units.py::_bind_required_resource_inputs。

最小回归先以8192元素零表复现失败，修复后实际C++消费者覆盖值/Jacobian/Hessian、128元素普通参数的空指针零值、资源空指针错误；大型稀疏模型额外断言全部C及头文件无资源区等长零表。10项编译单元回归、31项完整资源/native codegen回归通过；core ruff/format、strict mypy 73文件及23个教学源通过，docs check与API drift通过。新进程回归期间共享矩阵声明的类自引用触发NameError，补充future annotations修复；另格式化同期生成的_core.pyi空行，未改矩阵行为。

同数据Release/O3、三次独立进程交错测量保存在packages/fly_ruler/benchmarks/compilation/2026-10-16-native-resources-{linear,cubic}-required-input.json，保留旧initial/final系列作对照。26×32768 linear的embedded扩展13.901560MB→7.085776MB，减少约6.816MB资源区等长零表（新增入口检查有少量代码开销）；external扩展7.145288MB→0.329504MB，另带6.49MB压缩运行资源。新系列热调用旧常量/外置/内嵌为23.26/21.62/22.08µs，未退化。cubic 4096通道embedded为1.126MB、外置0.329MB，热调用均约5.88µs。nm确认embedded资源符号仍为R，只读64字节对齐，没有零表定义；没有将空间转移到RAM缓冲。

补齐用户指南的两层NPZ契约：声明时超过1024元素的受管数值载荷登记PayloadRef，系统artifact发布/save才写assets.npz；native活固定资源在lowering/adapter阶段统一绑定、不设大小阈值，external_npz写values(float64一维对齐资源区)+identity(uint8 ASCII)两个NPY v1条目，embedded写BIN。descriptor记录偏移/布局，原system artifact仍为数学权威。

Windows Docker后续方向：Windows宿主或Windows VM上的Windows容器可安装MSVC Build Tools、Windows SDK及x64 Python/CMake/CasADi/pybind11；embedded还需目标COFF objcopy。Linux普通Docker不能直接提供Windows内核；该方向仅方案，未执行Windows验收。官方依据：https://learn.microsoft.com/en-us/visualstudio/install/build-tools-container?view=visualstudio 与 https://learn.microsoft.com/en-us/virtualization/windowscontainers/deploy-containers/system-requirements 。

## 2026-10-16 Windows MSVC Docker验证工程

2026-10-16 续：用户明确授权实现Docker容器验证MSVC，并询问载荷阈值及资源收集范围。已交付tests/release/verify_msvc.py、tests/release/windows_msvc/{Dockerfile,Dockerfile.dockerignore,install.ps1,build.ps1,entrypoint.cmd,acceptance.py}及包内just test-msvc-docker。容器只复制本包Python/Rust源码，排除宿主扩展/target，不挂载工作区或飞机数据；安装VS17.x MSVC+SDK、Python3.12.10、Rust1.97.1，使用w64devkit2.5.0的GNU objcopy生成COFF，GCC不进入PATH。构建安装当前源码wheel，运行时断网验收scalar/batch×两资源模式的所有数值入口、变更p、删除原缓存后的新进程搬迁恢复及外置资源缺失失败。实际C/CXX compiler ID都须MSVC；报告、依赖清单与真实日志导出，失败保留本次容器。

排查并修复现有工具链身份探测对cl使用--version的错误，MSVC改用/?，GNU/Clang不变；回归在tests/core/codegen/test_builder.py。新容器调度/拒绝Linuxdaemon/失败保留边界及Linux数值预演在tests/release/test_msvc_docker.py。相关builder与新测试24通过；完整release测试36通过（含2个subtest），合并不同测试共51项。core/release ruff/format、core strict mypy 73文件及23教学源通过，docs check/API drift通过。默认版本Rust/Python安装URL返回200，w64devkit官方release资产已核对。

实际平台证据：docker info的OSType=linux；docker context仅有default unix socket。真实运行verify_msvc.py在构建前明确拒绝该daemon，无Windows镜像构建或MSVC执行结果。Docker buildx --check能读取Dockerfile，但Linux frontend发出Windows base平台及C盘WORKDIR解析警告；这只属静态检查，不记作Windows验收。下一步用Windowsdaemon运行入口；不以Wine/MinGW替代MSVC。

阈值答复按当前源码核对：公开声明API不可配置，PayloadRegistry.externalize内部threshold默认1024，按每数组size且严格大于才分流；本轮未新增公开阈值选项。入口是param/state/dstate默认值，interpolator及cubic准备数组，matrix_table及CSR索引，构建作用域内有限实数常量math.matrix（稠密/稀疏）。符号/普通Bool矩阵、作用域外矩阵、vector/普通字面量/zeros/ones/eye不因尺寸自动外置。native无该阈值：默认prune_unused按执行切片过滤ResourceCatalog，绑定linear网格节点、cubic跨度/基函数/拟合系数、固定矩阵及CSR索引；不打包p/初值/查询/动态矩阵/RHS，cubic不重复带原节点表。已同步user/dev说明。

官方方法依据：https://learn.microsoft.com/en-us/visualstudio/install/build-tools-container?view=visualstudio ；https://learn.microsoft.com/en-us/visualstudio/install/workload-component-id-vs-build-tools?view=visualstudio ；https://github.com/skeeto/w64devkit/releases/tag/v2.5.0 ；https://releases.llvm.org/20.1.0/docs/CommandGuide/llvm-objcopy.html 。

## 进展

- 2026-10-16：用户批准统一数值入口/default及资产清单→native派生打包，补齐回归；可变矩阵sparse语义、Windows/MSVC与PX4实际环境验收仍为待办。独立实施，不使用subagent。先接通表达式字面量及统一默认值，再贯通归档与部署选择。
- 2026-10-16：统一数值入口和默认值、AssetManifest与native打包已实现：PayloadPolicy/payload_policy提供上下文隔离的元素阈值；vector、隐式操作数、Bool及作用域外常量接入FFI资产引用，静态shape/axis与算法构造不物化。三个default共用数值/精确shape校验，列矩阵list与ndarray一致，保存/恢复均持有源快照。inline也保留身份，只有external引用写assets.npz；默认值继续可变。NativeResourceEntry记录source_assets，活字面量与固定表统一绑定两种adapter，空字面量保留无资源ABI。固定资源在Block及整机Function上标记不可微，消除AD内部等长切向零缓冲而保留查询/参数导数。
- 2026-10-16：验收证据：tests/core/test_numeric_assets.py的27项覆盖阈值边界/嵌套和线程上下文、快照及恢复只读性、三个default拒绝非法shape、四普通后端及两native模式、源资产关联和默认值排除、变更p/x/xd、fresh-process搬迁且Python不提取固定表、batch并发、空资源和4096元素值/一阶/二阶导数C真实编译执行。与test_state_default_artifacts合跑34项通过（/tmp/im215-numeric-final.log）；Rust库230项通过。core分批执行，发现示例目录/旧归档角色和原始默认值解码断言未同步，已修正并逐项复跑：8项目录/native bundle/空资源、12项状态声明及原采集次数回归通过；剩余core段均完成，无遗留运行错误。std/release全部通过；examples57通过、3显式平台例默认跳过。root check-packages/check-models/check-toolkit/check-docs均通过，最后对packages/docs再跑通过，core/std严格类型、API drift及docstring门禁通过。正式说明在docs/guide/components/core/05-codegen.md及dev/components/core/09-backend-lowering.md，架构事实见IM-219。未将Windows/PX4计划写成实测结果。
- 2026-10-16：用户确认当前结构sparse只覆盖固定有限实数矩阵和固定节点矩阵表，可变矩阵暂不实施、不作为本阶段验收项。已在docs/guide/components/core/02-expressions.md加入四类声明支持表，说明符号matrix即使sparse=True仍走普通表达式，param/state/dstate没有sparse声明或返回信号结构设置接口，default中的零不决定结构；矩阵表允许查询相关系数及其AD，结构取节点支持并集。同步dev后端lowering及matrix/三个声明的源码docstring，并用just api生成API。docs just check及just _drift通过；两个Python文件ruff lint/format通过。仅修改文档和docstring，未改变运行行为；未重复数值回归。
- 2026-10-16：用户授权提交本聊天全部改动；本次按文件与hunk区分共享工作区所有权，提交IM-215/IM-219实现、测试、性能系列、Windows容器验证工程及文档。IM-211的一维预排证据、IM-218的Windows VM工程与平台依赖说明、其他发布记录留在工作区，不纳入本次提交。不创建分支，不推送。复用已通过的数值/AD/搬迁、Rust、下游与根门禁证据；最后的sparse文档检查及API漂移通过。
- 2026-10-16：本轮收拢工作状态：Windows/MSVC实际验收已由IM-218完成并提交4f48fcf，不再作为未执行项；IM-221已完成纯观测、矩阵消费者融合和只读子视图默认零缓冲优化，相关回归/性能/根门禁通过。IM-215剩余验收仅为具体PX4 board/toolchain的链接、容量、RAM与启动运行证据。用户授权提交全部FlyRuler修改，排除fr_flexop。
