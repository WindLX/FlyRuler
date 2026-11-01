# Artifact 生命周期、缓存与搬迁

Artifact 系统把声明、Rust plan、后端程序和可搬迁运行包分开寻址；本章依据当前 manifest 与 loader 行为解释哪些文件承担什么职责。用户侧使用方式见[编译教程](../../../guide/components/core/03-compile.md)与[故障排查](../../../guide/components/core/07-troubleshooting.md)。

## 源码阅读表

| 源码（相对 `packages/fly_ruler`） | 阅读重点 |
| --- | --- |
| `python/fly_ruler_core/artifacts/store.py`、`artifacts/__init__.py` | manifest schema、file roles、内容键、依赖图与锁 |
| `python/fly_ruler_core/artifacts/io.py` | `save_model`、`inspect_artifact`、`read_model` 与原子目录替换 |
| `python/fly_ruler_core/compiler/compiler.py` | cache policy、命中、重建、发布与 native 工程构建 |
| `python/fly_ruler_core/compiler/model_loading.py`、`program_loading.py` | 目标校验、共享后端恢复及默认参数打包 |
| `python/fly_ruler_core/codegen/casadi/persistence.py` | 共享函数图及单入口 CasADi 文件的读写 |
| `python/fly_ruler_core/payloads.py` | 资源载荷 inline/external 编码、保存与路径校验 |
| `python/fly_ruler_core/runtime/model.py` | inspection 暴露的文件、source、plan 与资源 |

## 阶段与内容键

ArtifactStore 按 system → plan → program/backend 的依赖链组织目录。System 键由 schema v6 与规范化 SystemIR（含表达式）计算；plan 键进一步包含 plan schema v9、system 键和 Rust `_core` 扩展二进制指纹。Program 键包含 plan 键、backend 名、已知 backend 库版本、`dt`、integrator、SO(3) integrator、`prune_unused`，并对实际选入的 codegen Python 文件和 Jinja 模板计算文件指纹；CasADi 还将函数构建文件纳入指纹。

这套实现并不声称任意自定义 backend 实现会自动进入键：未识别的自定义 backend 库版本记为 `custom`，纳入的 lowering 文件集合也是内核明确选择的文件。自定义实现若会改变结果，应使用可区分的 backend 名或自行约束产物生命周期；不要把 `Backend` 名称误解为实现代码哈希。

Native artifact 在 program 层之后依据目标、固定 batch size、线程数、build type 和 denormal_mode 等目标配置生成扩展；这些构建输入与可执行文件属于 native 实现身份。外层 artifact manifest schema v6 校验 kind、key、metadata、依赖及文件角色；plan metadata 自有 schema v9；序列化的 Rust CompiledPlan 还有其内部 envelope 版本。版本边界各自校验，不应手工拼接跨版本文件。

包含 `call` 时，数学定义和静态属性进入 SystemIR 内容键；program 身份在取得 Rust plan 后计算，只纳入该裁切策略实际保留调用的后端 revision、能力和阶数声明，以及 core 的 `ops.py` 绑定实现指纹，继续影响 native 与项目键。无关注册和已裁切调用的实现修订不参与 program 身份；关闭裁切时这些调用重新成为身份的一部分。Bundle 记录已编译模型绑定的算子要求快照，load 核对显式注册与 plan 节点；提供者代码不由 artifact 自动导入。改变实现修订后需重新 compile；旧 plan schema/envelope 由现有版本校验拒绝。

表达式根采用 DAG v1 的拓扑节点表，system 规范化、inspection 与 Rust plan 序列化都保留局部引用，不展开共享子图。编号按结构生成，关键字排序，`expr_id` 在规范化时移除。Rust plan envelope 当前为 v11；旧计划需重新编译，声明 IR 的树形输入仍可读取。格式细节见[编译资源章节](15-compilation-resources.md)。

## v2 缓存目录：模型分组、阶段并列

`_ArtifactStore.locate(model_name, kind, key)` 是所有阶段的位置事实源。缓存布局版本为 v2，与 manifest schema 独立：

```text
artifact_dir/v2/<模型分组>/
  system/<完整 system_key>/
  plan/<完整 plan_key>/
  program/<完整 program_key>/
  native/<完整 native_key>/
    manifest.json
    <扩展模块>.pyd 或 .so
    resources/
    src/
    configure.log
    build.log
  project/<完整 project_key>/
```

所有内容键保留完整 64 字符，不因 backend 或 batch 再嵌套一层。模型名沿用保守目录名规范化，原名保留在 metadata；同名但不同结构仍由内容键区分。不同积分步长和构建选项可并存，system/plan/program 按各自内容身份共享。依赖关系由 manifest 的相对引用表达，不从父目录推断；模型分组之间不引入全局共享文件库。`convert` 与从 CasADi program 导出工程沿用来源模型分组，不改用调用方另一编译器的缓存根；因此同内容模型位于不同目录时，派生产物不会引用另一模型的短期文件。

新构建只写 v2，不扫描、搬迁或删除旧布局。清单必须声明 schema 6 与 layout_version 2，旧缓存及旧归档明确拒绝并要求重新编译；`reuse` 缺少 v2 缓存会冷构建，`readonly` 则明确报未命中，不隐式编译。整理某个模型可定位 `v2/<模型分组>`，但不能在仍有进程加载其 DLL 或正在构建时删除。交付使用 `Compiler.save`，不是手工复制一个 native 目录。

Windows 用户路径先展开并规范化，文件操作使用 extended 绝对路径，日志、公开 Artifact 和清单引用保留普通路径。`_paths.py` 收敛盘符、UNC 和已有前缀处理；CMake/MSVC 使用短临时目录，不直接接收缓存的 extended 路径。CasADi C 源码也先生成到短目录，再由 Python 发布；CasADi 持久化使用序列化字符串经 Python 文件接口读写，避开第三方窄字符文件流。

## 文件角色与资源

Store 的文件角色枚举标明文件语义，而不是仅凭文件名猜测。System artifact 持有规范 IR 与资源资产；plan artifact 持有压缩后的编译计划及摘要/布局；program artifact 持有后端生成源码、布局及可选的目标文件。公开 bundle 中，`model/` 保存 `system_ir.json`、`compiled_plan.bin.zst`、`layout.json`，有资源时保存 `assets.npz`；`runtime/` 保存 Python `generated.py`、CasADi 的共享 `function_graph.casadi` 与 continuous、constrain、discrete、flow 单入口文件，或 native 扩展模块。CasADi bundle 不要求包含生成 Python 源码。manifest 校验声明的角色文件存在，并按依赖 manifest 递归打开图，遇到环或角色错误即失败。

`PayloadRegistry` 把小载荷内联在规范 JSON，把超过阈值的数组外置为安全的资产键引用；路径清理后载荷以 `.npz` 保存，加载使用 `allow_pickle=False`。Rust plan 只保留 payload 引用元数据，数组仍由 Python 保存和恢复。系统 artifact 已存在时 publish 复用其压缩资产，不重复收集/压缩，这是跨后端或积分设置复用缓存的热路径不变量。

## 只读取拓扑

`fly_ruler_core.artifacts.read_topology(path)` 接受明确的当前格式产物目录或清单，与完整加载共用清单版本和结构规则；沿依赖定位唯一系统拓扑，只读取并校验该文件，不打开独立数值资产、计划、生成源码或 native 模块。Graph 的构建目录自动发现位于 std，模型对象则直接提供内存检查视图。完整运行产物加载仍执行全部文件与依赖校验，不因拓扑查看而放宽。

## 编译、并发发布与 cache_policy

Compiler 先用 SystemIR 算 system/plan key，在 plan 锁内复查、构建并发布缺失计划，然后从 plan 的活调用建立绑定快照与 program key。不同 backend 共用已发布的 plan；program 锁只协调该后端产物。命中时跳过 Rust 计划构建，仍按所选 program 键恢复相应 backend。`cache_policy` 决定是否复用、重建或只读：`reuse` 使用命中项并在缺失时构建，`rebuild` 不复用现有 program/native 项，`readonly` 仅允许命中且 miss 时抛出 `FileNotFoundError`，`off` 不持久化 artifact 但模型仍可正常执行、provenance key 为空。检查 `CompilationReport` 的 `cache_hit`、各阶段目录和进度事件可判断实际走过的路径。

Store 对目标目录协调文件锁，写 JSON/bytes 采用临时文件替换；发布先完成文件再写 manifest。Native/project 在同级 staging 目录构建，成功后替换正式目录，随后重新打开正式 manifest；同级目录保证依赖相对深度不变。构建失败保留旧缓存与新构建日志，替换失败恢复旧目录。Windows builder 在短工作区仍有效时将模块直接复制到 staging 的正式模块位置，避免先复制回 src 再复制一次。相同内容键的并发编译因此汇聚到同一个目录，读者不会看到半份 manifest 指向缺失文件。`save_model` 面向用户搬迁包，使用 `staged_output` 在目的目录旁构建完整暂存树，再替换目标目录；替换失败时恢复旧目录。`overwrite=False` 时非空目的目录拒绝覆盖。

## 保存、检查、加载与搬迁

`model.inspect` 提供 system IR、raw plan、源码、runtime 文件和解析后的 assets。`save_model(model, output_dir)` 将可重建信息及当前执行目标需要的运行文件写入 bundle，并记录 backend、target、数值设置；native bundle 还记录平台、机器、Python ABI 与 `denormal_mode`。`inspect_artifact(path)` 读取 manifest 摘要，不执行模型；`read_model(path)` 校验依赖和 schema、解出资源、源码或 runtime 文件，构造 `ModelArchive`。

`load_model(path, target=...)` 必须请求与 bundle 相符的目标。缓存直接命中、锁后命中和 bundle 加载都先由 `read_model` 准备一次 `ModelArchive`，再交给 `compiler/program_loading.py::restore_program(archive, backend)`。前者解码 plan、注册 assets、读取源码并核对绑定快照；编译命中已有 plan 与规范 IR 时可直接传入，不再解码或读盘，但仍需加载该归档的 assets。后者只消费准备结果并选择生成源码或 CasADi 函数图适配器，不再重复读取源码或注册 assets。

缓存命中直接复用归档的 inspection，布局只构造一次，不在编译器末尾再次扫描 payload。Program 依赖中的 IR 文件仍采用摘要形式；`compile()` 的 inspection 则复用本次内容键准备的完整规范 DAG，缓存命中不丢失表达式。

非 CasADi Python backend 通过原 `BackendGenerator.restore` 执行保存源码；CasADi 核对 manifest 的算子要求后，直接反序列化共享图，不执行源码、不重新构造资源或局部内核，也不自动导入提供者。`parameter_defaults` 从同一 plan 的默认值与 payload 打包参数，供 CasADi 和 native 共用；native/native_batch 检查 target 类型、NumPy backend、batch_size 与 denormal_mode 后加载扩展。策略不匹配时报错；缺失 denormal_mode 的 native 归档拒绝加载，不在 load 时改变二进制的执行策略。

Native 二进制还依赖运行平台、Python ABI 及动态库环境，因此搬迁前需匹配构建环境；搬迁 Python 或 CasADi bundle 则仍需目标依赖。Bundle 是可加载归档，不等于任意平台可移植的静态文件。

工程的内容身份不包含用户交付目录：同一模型和 `CppTarget`/`Px4Target` 导出到不同目录时复用同一工程 artifact。缓存中的路径提示使用相对位置，复制到目的目录后再生成 PX4 README 与返回的构建提示，使绝对路径指向本次交付位置；模型名、模块名和目标选项仍参与内容身份。

## 贯穿例子：同一系统切换积分器并搬迁

一份带查表载荷的 `flight_model` 首次以 NumPy、`dt=0.01`、RK4 编译时，system artifact 保存 IR 和资产，plan artifact 保存 Rust 计划，program artifact 保存 NumPy 源码及布局。再以 JAX 编译时，系统和 plan 内容可复用，但 backend 名/库版本变化产生另一 program key。若只将 integrator 改为 Euler，system 与 plan 身份仍可复用，program key 因积分配置不同而改变。将前一个已编译模型 `save_model` 后，接收方用 `inspect_artifact` 可先看 bundle target 和 settings，再由相符的 `load_model` 恢复；若是 native_batch，batch_size 不匹配会在加载边界拒绝。

## 关键结构与不变量

- 键按依赖阶段构造；系统 IR、编译器二进制、lowering 文件、数值设置分别影响不同层身份。
- Manifest schema v6、plan schema v9 和 Rust plan envelope 是不同版本边界。
- `ArtifactFile` 角色是读写契约；manifest 中声明的文件必须存在且依赖图无环。
- 大型 payload 由 Python 外置管理，Rust IR/plan 只承载引用和元数据。
- 编译 store 的锁与原子文件发布保护同键并发；用户归档通过 staging 降低覆盖中断风险。
- `cache_policy="off"` 仍能执行，只是不依赖持久 artifact；自定义 backend 实现代码不会自动全量参与键。

## 修改影响与窄回归

改 schema、角色或键字段必须同步 `store.py` 的写入/校验、`artifacts/io.py` 的归档以及 `model_loading.py` 的恢复，并明确旧产物的拒绝策略。改 payload 编码要检查跨 system/program 复用与搬迁；改锁或 staging 时检查同键并发发布与覆盖失败恢复。

| 变更 | 最窄回归命令 |
| --- | --- |
| 内容键、manifest、payload | `cd packages/fly_ruler && just test-python-one tests/core/test_compiler_artifacts.py` |
| save/inspect/load 或 cache policy | `cd packages/fly_ruler && just test-python-one tests/core/test_runtime_bundles.py` |
| 并发发布与缓存策略 | `cd packages/fly_ruler && just test-python-one tests/core/test_compiler_artifacts.py` |

包级 `just test` 还包含 Rust、发行与教学回归，范围大于这些变更通常需要的首轮反馈。

## 相关页面

- [编译与计划](../core/03-compile-plan.md)：system/plan 的上游来源
- [后端 lowering](09-backend-lowering.md)：program artifact 的生成逻辑
- [Runtime ABI](10-runtime-abi.md)：恢复后模型的数组与调用约定
- [运行时与产物](../core/05-runtime-artifacts.md)：运行入口与排障顺序
- [编译教程](../../../guide/components/core/03-compile.md)、[故障排查](../../../guide/components/core/07-troubleshooting.md)：用户侧流程
