---
id: IM-225
kind: work
group: core
title: 修复Windows native长路径下编译产物复制与缓存加载
status: done
completion_note: 完成统一Windows长路径、v2模型分组缓存与单次发布；按最新决定只支持schema6/layout2，旧缓存及旧归档明确拒绝并要求重新编译。最终Windows wheel的12项新进程缓存与归档搬迁验收通过，core/std全量回归通过，发行由IM-227继续推进。
completion_evidence: packages/fly_ruler/tests/release/windows_msvc/long_paths.py；packages/fly_ruler/build/release-v015/evidence/windows-long-paths-publish/report.json；packages/fly_ruler/tests/core/test_artifact_layout_v2.py；docs/dev/components/core/11-artifact-lifecycle.md
---

## 目标

修复Windows native在深层artifact目录下“编译成功，但复制.pyd回缓存时报FileNotFoundError/WinError3”的问题，贯通短工作区编译、产物复制/发布、缓存命中和新进程加载。使用统一的内部路径处理，用户继续传普通Path/str，不新增开关，不要求模型维护者缩短项目目录或修改机器注册表才能正常使用。

本轮按已确认方案实施上游通用修复，保留 IM-223 的 subnormal 改动；不使用 subagent，不修改 fr_flexop，不提交、推送或发布。

## 验收

1. 在真实Windows x64、CPython3.13、MSVC环境构造每个路径分量合法、最终.pyd路径超过260字符的持久artifact根。先记录版本、生成器、LongPathsEnabled现值，保留修复前失败与修复后成功的命令、configure/build日志和报告。Linux上mock platform的单测不能代替这项验证。若原环境不可复现，先用分段诊断查明实际失败路径，不把长路径推测写成已证实结论。
2. 冷构建成功：CMake使用短source/build目录，日志留在正式artifact；.pyd在短工作区有效期内单次复制到native暂存目录，资源及manifest全部就绪后发布，src不长期保留第二份.pyd，临时编译目录回收后仍能执行真实模型。数值对照CasADi，至少推进多步并查询observe。
3. 缓存加载成功：退出生产进程后，在新进程分别使用reuse和readonly命中同一深层缓存；证明没有再次调用CMake，临时编译目录已不存在，模型仍能推进/观测并给出相同结果。不能只在同进程因sys.modules复用而判定加载成功。
4. 归档恢复成功：把native模型保存到另一个长路径目录，在新进程用load_model恢复并运行；恢复不依赖原临时构建目录。外置资源模式必须读取实际NPZ；embedded也覆盖复制和装载关键路径。标量完整链路必测，batch共用路径入口至少有一个真实冒烟，不做无意义全组合。
5. 同时覆盖短普通路径、含空格/非ASCII目录，以及含相对段的用户路径经规范化后的等价结果；单测验证盘符路径、UNC形式和已有extended前缀的转换规则，无需为此创建网络共享。Linux现有native构建/缓存入口不变。
6. 失败诊断输出阶段、源/目标绝对路径与字符数、相关父目录存在性及原始winerror；不吞异常，不静默换根目录或关缓存。不发布不完整manifest；失败清理不删用户已有有效缓存。文档解释自动处理边界、日志定位和短artifact_dir的临时验证方法；如公共文档/API说明受影响，同步更新。

## 当前下一步

实现与新布局验收已完成；v0.1.5发行由IM-227推进。旧布局和旧归档不再兼容，使用方须从模型声明重新编译。

## 进展

### 实现

- `_paths.py` 统一普通路径与 Windows extended I/O 路径，覆盖盘符、UNC、已有前缀和规范化相对段。公开 Artifact 路径及 manifest 相对引用不带机器 extended 前缀；复制错误保留原异常及 stage/src/dst/length/exists/parent_exists/winerror。
- `_ArtifactStore.locate` 统一 system/plan/program/native/project 的 `v2/<模型分组>/<kind>/<完整64字符键>` 位置。布局版本2与manifest schema5分离；旧缓存不移动、不扫描，旧显式归档仍可加载，readonly 缺少v2则报未命中。
- Windows 保留短 CMake/MSVC 工作区，CasADi C 生成也先使用短目录；builder 在临时目录有效期内单次复制扩展到 native 发布位置，src不再保留重复扩展。运行资源目录只收集描述/NPZ，不复制 embedded 原始块和构建 adapter。
- native/project 同级 staging、manifest 最后发布、成功替换后从正式位置加载；构建失败保留旧缓存及诊断源码/日志。资源、锁、清单、CasADi 文件流、归档保存恢复均覆盖长路径；保持旧 Function.save 文件格式。
- C++ external_npz 的 Unicode 路径补齐 extended 处理。测试安装脚本不再修改机器 LongPathsEnabled；IM-223 的 denormal_mode 与线程策略保持，本轮未修改 fr_flexop。

### Windows 真实验收

专用 Windows 11 x64/KVM，CPython3.13.2、C/CXX均为MSVC19.44.35229.0、Ninja。候选Python源码配合已发布0.1.4的ABI3核心扩展，模型扩展由MSVC真实编译；本轮没有发布新wheel。

- 已发布0.1.4复现：CopyFile2源112字符、目标271字符，源与目标父目录均存在，WinError3；短根模块227字符成功。更深根还会在创建锁目录时失败。原失败根在新布局下模块197字符成功。
- 在 LongPathsEnabled=0 下，scalar external_npz、scalar embedded、batch external_npz 各自完成 cold→独立进程reuse→独立进程readonly→搬迁后独立进程load，共12项通过。缓存模块377/380字符，搬迁模块307/310字符，所有单个路径分量合法；包含空格、中文和cache/../cache。
- 四步推进及每步observe与CasADi对拍，容差1e-12；生产进程退出、短编译工作区已删除；reuse/readonly/load禁止CMake configure/build。搬迁后原缓存位置不可用；external实际读取NPZ，embedded运行目录仅保留资源描述。
- 旧0.1.4在相同CPython3.13产生的native与CasADi归档，均由新源码在独立进程显式加载并求值成功。
- 保存修复前后命令、完整configure/build日志和JSON。专用VM原长路径策略为1；完成策略0验收后恢复原值并正常停机，保留磁盘与恢复入口。

### Linux 回归与门禁

- core/std/release全量执行：1720 passed、51 skipped、2 subtests passed；两项失败分别是旧目录父级推断和强制开启注册表的过时断言。已按新契约更新，相关文件及新增路径/布局/旧格式/并发/失败保留回归定向复测63 passed。
- 最终资源窄回归22项通过；IM-223策略及归档窄回归29项通过。新增回归覆盖完整键、模型分组隔离、同名结构变化、多dt共享、readonly不扫描旧树、显式搬迁、旧CasADi文件流、同键并发及失败保留原缓存。
- 根级check-packages、check-models、check-toolkit、check-docs通过；最终core strict mypy、core/release lint与格式通过。完整回归的51项跳过由既有环境门禁决定，未将跳过记作通过。

### 事实源与证据

- 实现：`packages/fly_ruler/python/fly_ruler_core/_paths.py`、`artifacts/store.py`、`compiler/compiler.py`、`codegen/casadi/builder.py`、`runtime/native.py`及对应持久化/资源adapter。
- 可重跑Windows入口：`packages/fly_ruler/tests/release/windows_msvc/long_paths.py`；路径/缓存回归：`packages/fly_ruler/tests/core/test_artifact_layout_v2.py`、`test_filesystem_paths.py`、`test_native_library_paths.py`、`codegen/test_builder.py`。
- 正式说明：`docs/guide/components/core/05-codegen.md`、`docs/dev/components/core/11-artifact-lifecycle.md`、`09-backend-lowering.md`；API参考已重新生成。
- 本机原始证据（ignored）：`packages/fly_ruler/build/im225/windows/report.json`（最终第7轮）、`im225copyaudit.json`/`.log`、`im225originalroot-fixed.json`、`im225legacy-baseline.log`/`im225legacy-candidate.log`及各目标configure/build日志；Linux日志在`packages/fly_ruler/build/im225/linux/`。
- 2026-10-16：发布准备期间按用户新决定删除旧布局兼容：manifest升至schema6并要求layout_version2，旧缓存/旧归档明确拒绝；CasADi仅从共享函数图恢复，缺失浮点策略的native归档不默认inherit。Graph同步只读取当前清单。新归档保存、搬迁及新进程加载合同保留，原先旧归档正向验收不再是当前验收要求。

## 历史进展

### 2026-10-16 设计及实施过程

### 已有事实与证据

- 用户在Windows运行fr_flexop的nonlinear/native服务，使用CPython3.13.2；traceback进入fly_ruler_core/compiler/compiler.py的convert/_build_native_program，再进入codegen/casadi/builder.py第170行的shutil.copy2(module, result)，最终在Python shutil.py调用_winapi.CopyFile2时抛出FileNotFoundError: [WinError 3] 系统找不到指定的路径。
- 对照已发布0.1.4源码：Windows builder先copytree到TemporaryDirectory(prefix="fr-native-")的短src，调用_build_native_in_place；该函数要求CMake configure/build都返回0，并查找到扩展文件后才返回module。失败点发生在随后复制回正式source_dir，不是C/C++编译错误。compiler之后还会把src中的.pyd再复制到native_dir，第二次复制也需覆盖。
- 缓存布局为artifact_dir/FLEXOP_Nonlinear/<64字符模型键>/targets/native/<64字符native键>/src/<模块文件名>.pyd。用用户同长度的项目根和CPython3.13 x64模块名估算，目标路径约268字符；保留examples/../路径段时约280字符。数字为按布局计算，不是用户报错时的实测src/dst。
- 尚缺：失败时的源/目标完整路径、Windows长路径策略、短artifact根重试结果；本会话没有在Windows复现。不能仅凭WinError3断言MAX_PATH就是根因。
- IM-218已实现短工作区构建；runtime/native.py已有Windows盘符/UNC的extended路径转换用于.pyd装载，native_resources.cpp已有Windows资源读取处理。应核对复用这些能力，不能把已存在的装载支持当作全新功能重复实现。IM-218/IM-222原验收成功不代表本用户的目录长度和机器策略也已覆盖。

### 根因假设与判别

1. **首要假设：复制回正式缓存触发Win32长路径限制。** 预测：同一wheel/模型/编译器，仅把artifact_dir改为短绝对路径（例如D:/frc）即通过；长目标父目录和源模块实际存在，而普通CopyFile2路径失败。规范化后在正确Win32边界使用extended绝对路径应消除失败。短根成功是重要证据，仍应检查实际失败路径。
2. **次要假设：目标目录缺失/相对路径或工作目录处理有误。** 预测：诊断显示目标父目录不存在，或规范化前后指向不同位置；即使长度未超限也可失败。修复明确的目录所有权/规范化问题，而不是用盲目重试掩盖。
3. **次要假设：源.pyd在查找到复制之间消失或被外部软件移走。** 预测：copy前源已不存在；短根也可能失败。保留阶段证据后再处理实际生命周期/外部干扰，不预先加入杀毒白名单、权限提升或静默fallback。

### 推荐修复方案

**保留完整内容键、缓存语义和短编译工作区，统一采用下述v2模型分组、阶段并列布局，并在实际文件系统/装载边界处理Windows长路径。** 不截断内容键、不搬迁用户的缓存根，也不关闭缓存。

1. **路径契约：** 用户输入仍是普通路径。先expanduser并形成规范化绝对路径，消除相对段；进入需要的Windows API时转换为extended路径：盘符路径用`\\?\`，UNC用`\\?\UNC\`，已有前缀不重复。普通路径用于日志及可移植manifest的相对引用；避免把机器绝对前缀写入内容标识/可搬迁归档。优先收敛现有native loader的转换逻辑为小型内部能力，按真实边界复用，不建立通用文件系统框架。
2. **编译阶段：** CMake/MSVC继续使用短临时source/build，生成的CMake输出继续指向当前source目录，避免TryCompile/PDB叠加长路径。核对正式源码/外置资源到短目录的copytree，以及正式位置configure/build日志的创建，不能只修最终copy2。不要把extended路径不加区别地塞进CMake/编译器参数。
3. **复制/发布阶段：** 覆盖短工作区.pyd→正式src、正式src→native_dir、资源文件和归档发布的实际文件操作。源、目标均按明确路径契约处理，目标父目录由相应阶段保证存在；在已存在的发布机制中保留失败一致性和原始错误。不得以copyfileobj静默回退、忽略错误或临时关闭cache作为正式方案。
4. **加载阶段：** 保留并复用runtime/native.py现有extended.pyd路径处理，核对cold/reuse/readonly/load_model均走同一加载入口；外置资源路径也要在Windows下可实际打开，不能只证明DLL能import。装载后不依赖短编译目录。归档保存/恢复中的文件复制与资源定位纳入这条链路。
5. **可诊断性：** 在失败的实际边界附带stage/src/dst/length/exists/winerror，并保留异常链及正式日志。不要为了取诊断信息覆盖原异常，也不要将系统策略开启当作默认修复。可在隔离VM中明确测试未启用长路径的场景，不修改用户宿主机策略。

### artifact_dir布局：模型分组，阶段并列

全局按kind分组的初稿会把同一模型的产物分散到不同顶层目录，不采用。推荐保留一个可读模型目录，但取消system_key之下继续嵌套plan/program/native的结构：

```text
artifact_dir/
  v2/
    FLEXOP_Nonlinear/
      system/<system_key>/manifest.json
      plan/<plan_key>/manifest.json
      program/<program_key>/manifest.json
      native/<native_key>/
        manifest.json
        _fly_ruler_native_<现有模块标识>.<平台扩展后缀>
        resources/...
        src/...
        configure.log
        build.log
      project/<project_key>/...
    FLEXOP_LPV/
      ...
```

图中每个key都保留完整64字符；实际目录类别沿用现有ArtifactKind，不因backend/batch再叠加层级，其配置和后端名称在manifest/日志说明。所有层级是实际目录，key是多个可并存版本的占位符，不是单个固定latest槽位。

**三个概念分开：** 模型名用于浏览分组；完整内容键用于识别特定配置的不可变产物；manifest依赖用于表达阶段关系。模型分组沿用现有名称规范化规则，完整原名保留metadata；规范化同名或同名不同模型不把文件写入同一无key槽位，完整内容键仍区分它们，不把可读名称当唯一模型身份。不引入全局对象库+模型索引双层视图、软链接/junction、随机ID或索引数据库。

**一个模型有多个版本：** 同名模型更改结构、dt、积分器、backend、编译器或编译选项时，各种有效key并存；每个native的manifest指向它真正使用的program/plan/system。system不因dt不同重复存储，同一program不因编译选项不同重复生成。此处的复用限定在模型分组内，不为跨名字模型的磁盘去重增加全局存储层。物理目录只保留一个key层，不用“模型版本目录→阶段版本目录”再次嵌套两个64字符键。

**路径收益：** 本例去掉一个64字符父键和targets层，增加v2层、保留模型名，预计比原路径减少约70字符；实际新旧路径长度要由验收报告列出。优先消除嵌套，不截断为16/32字符键，省去短键碰撞分配、前缀伸长和额外锁规则。完整key及其校验契约不变，日志展示可以缩写。Windows路径边界修复仍须保留，不能靠新布局碰巧低于260字符作为验收。

**编译源码和可执行产物：** native目录保存正式.pyd、必要资源、可诊断源码和日志；src只放生成源码，不再长期保存第二份相同.pyd。CMake/MSVC仍在短临时目录编译，不将长路径下的build/CMakeCache/PDB作为恢复必需物。builder与compiler由一个明确发布所有者在临时目录有效期内完成临时.pyd→正式native目录的单次发布；不能只删除一次copy2，却返回已清理临时目录中的路径。若现有builder导出契约被其他调用方使用，逐一更新其调用与生命周期，不破坏项目导出模式。

**统一定位：** _ArtifactStore集中生成model_group/kind/key位置与锁位置；locate_plan、locate_program及native/project调用同一定位规则。不得再从dependency("system").path.parent拼targets目录。依赖清单保留相对引用，save/load按manifest依赖图收集，不假设依赖是父目录。并发发布按相应分组、kind和完整key互斥，manifest最后发布。artifact_dir仍是用户选择的根，不新增布局开关；布局版本v2与manifest schema版本分离。

**用户操作：** 查找/清理某个模型时只需定位v2/<模型分组>；清理整个分组会使其缓存冷重建，不能在仍有进程加载其中DLL或正在构建时直接删除。分组内只挑一个native目录手工复制并不构成完整模型导出，交付仍使用现有save_model收集依赖。不同模型名的分组不互相引用全局共享缓存文件，从而保持分组级整理的局部性。

**升级与验收：** 新构建写v2，不自动移动/删除旧缓存。旧manifest/归档的显式load_model仍需可用；升级后可能冷重建，readonly缺少新布局缓存则明确报未命中，不隐式编译。实现者核对并说明旧readonly定位行为；若要求自动复用旧布局，需明确迁移设计，不能在读取时无提示扫描旧树。新增实测覆盖同名模型结构更改、多个dt/backend/编译选项并存及正确共享上游产物、不同模型分组隔离、同键并发发布、新进程reuse/readonly、旧产物显式load和save/load搬迁。同步目录布局说明与示例，不只改native一级。

### 验证执行顺序

- 使用小型公开模型制造与FLEXOP相同目录深度；先在0.1.4上执行长根冷构建，再只换短根执行，记录是否同样失败。
- 源码修复前补上覆盖真实复制调用边界的回归，复现失败再修复。现有test_windows_stages_long_artifact_path_and_keeps_logs仅在宿主mock Windows，不能验证CopyFile2或LoadLibraryEx对真实长路径的行为。
- 使用同一长根复验冷构建，在进程退出后执行缓存reuse/readonly，最后执行另一个长根的save/load恢复及数值响应对拍。每次区分编译失败、复制失败、装载失败、资源读取失败，不用“没有异常”代替数值验收。
- 完成相关builder/runtime/artifact窄测试及现有Windows验收入口；有代码、API/用户文档变更时运行所属门禁。真实Windows未跑的项明确保留未完成，不用Linux模拟结果标done。

### 关系与实现范围

- **IM-218：** 复用并补齐其Windows短编译工作区方案，不撤销已有MSVC/PDB修复。
- **IM-222：** 继承0.1.4发行验收环境和报告方式，补上用户目录长度/策略差异；本工单不自动授权发行或推送。
- **IM-224：** 独立问题。该项是cache_policy=off加载DLL后的WinError5清理告警，本项是复制时的WinError3及长路径端到端正确性。两者共享临时目录边界但验收不能互相替代，不用FreeLibrary或强删已加载DLL解决本项。
- **IM-223及当前并行修改：** 不改变denormal_mode、数值数学、线程策略或其他native功能。实现前检查当前diff，与已有owner协调共享native/artifact代码，不覆盖他人修改。
- 本事项仅修改上游通用路径/构建/产物加载实现及其测试、文档；不调整fr_flexop的模型、dt、server时序、编译缓存默认策略，不引入用户必须设置的额外配置。

### 事实源与接手入口

- packages/fly_ruler/python/fly_ruler_core/codegen/casadi/builder.py：build_native_module、_build_native_in_place。
- packages/fly_ruler/python/fly_ruler_core/codegen/casadi/native.py及templates/native_python/CMakeLists.txt.jinja2：输出位置与生成资源。
- packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py：_build_native_program、第二次.pyd复制、缓存命中和load调用。
- packages/fly_ruler/python/fly_ruler_core/runtime/native.py：load_native_functions与现有Windows扩展路径转换。
- packages/fly_ruler/python/fly_ruler_core/compiler/model_loading.py、artifacts/io.py、artifacts/store.py：load_model、保存/恢复和发布。
- packages/fly_ruler/python/fly_ruler_core/codegen/casadi/templates/native_resources/native_resources.cpp：Windows外置NPZ读取。
- packages/fly_ruler/tests/core/codegen/test_builder.py、tests/release/windows_msvc/及IM-218/IM-222：现成回归与真实Windows入口。
- 官方CopyFile2路径约束：https://learn.microsoft.com/windows/win32/api/winbase/nf-winbase-copyfile2
- 官方长路径策略与extended语法：https://learn.microsoft.com/windows/win32/fileio/maximum-file-path-limitation
- 2026-10-16：开始实施：先在隔离 Windows/MSVC 环境复现 0.1.4，随后统一长路径、v2 目录定位及单次发布；保留 IM-223 修改，不修改 fr_flexop。
- 2026-10-16：真实复现完成：隔离 Windows 11 x64、CPython 3.13.2、MSVC 19.44/Ninja，LongPathsEnabled 原为 1，专用 VM 测试设为 0。发布 0.1.4 在 builder.copy2→CopyFile2 报 WinError3：源路径112字符、目标271字符，源与目标父目录均存在；仅换短根后227字符模块成功。更深根在 mkdir/锁阶段也可失败。原始日志和路径见专用VM exchange/im225copyaudit.json、im225copyaudit.log、im225repro.json。开始候选端到端验收。
- 2026-10-16：v2与单次发布已贯通system/plan/program/native/project，完整64位键保留；失败构建保留旧产物。Windows最终源码候选12项全部通过：scalar external/embedded、batch external各cold/reuse/readonly/load；LongPathsEnabled=0，模块377/380字符，搬迁后307/310字符。原失败根复验新布局模块197字符成功（旧复制目标271字符），另用更深根确认不是仅靠变短通过。旧发布0.1.4产生的native及CasADi归档由新源码在独立进程显式加载均成功。证据集中在packages/fly_ruler/build/im225/windows/。
