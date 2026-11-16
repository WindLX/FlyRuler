# Artifact 生命周期：身份、保存与恢复

产物层区分可再次生成目标的模型程序、已有生成结果的目标程序和可独立构建的源码工程。用户侧流程见[编译教程](../../../guide/components/core/03-compile.md)；运行数组与函数契约见[Runtime ABI](10-runtime-abi.md)。

## 源码阅读表

| 源码（相对 `packages/fly_ruler`） | 阅读重点 |
| --- | --- |
| `python/fly_ruler_core/model/program.py`、`model/settings.py`、`artifacts/target.py`、`codegen/options.py`、`operation.py` | ModelProgram、TargetProgram 与三类设置 |
| `python/fly_ruler_core/artifacts/reader.py`、`manifest.py` | 只读打开、版本边界、文件角色与依赖遍历 |
| `python/fly_ruler_core/artifacts/codec.py`、`description.py` | 恢复模型/目标事实与描述投影 |
| `python/fly_ruler_core/artifacts/store.py`、`_publication.py` | 通用内容键、完整性、锁、闭包复制与 staging |
| `python/fly_ruler_core/compiler/` | Rust 准备与仅文件的目标生成 |
| `python/fly_ruler_core/projects.py` | C++/PX4 工程导出与部署描述 |
| `python/fly_ruler_core/artifacts/casadi.py`、`model/assets.py` | 既有函数图和固定数值载荷格式 |

## 三种可交付对象

| 对象 | 保存内容 | 消费方式 |
| --- | --- | --- |
| `ModelProgram` | 规范拓扑、现有 Rust plan、模型设置、准备资源、完整身份、默认值与资产 | `read_program` 后再次生成支持的目标 |
| `TargetProgram` | 模型依赖闭包、目标设置、生成文件、算子与运行要求 | `runtime.bind` 绑定已有实现；`read_program` 取回模型 |
| `SourceProject` | 工程源码、模型闭包与 `flyruler_model.json` 部署描述 | 使用目标工具链构建；ROS2 等下游消费描述，不补写第二套布局 |

外层清单使用 schema 7、layout_version 2，公开交付种类分别为 `model-program`、`target-program` 与 `source-project`。内部缓存按 plan、target-program、source-project 组织；这些阶段标签不是新的公共对象类型。旧公共产物格式拒绝读取，需从声明重新生成；不会扫描、搬迁或删除用户旧缓存。

准备缓存的编译实现指纹采用 plan schema 9，压缩 Rust `CompiledPlan` envelope 写入 schema 12，读取仍支持 11。schema 11 计划没有诊断注释，解码时从其原表达式恢复逻辑 dtype，单位与说明为空；历史槽位顺序不变。它们和外层清单是独立版本边界，不能因外层更新推断 Rust 格式改变，也不能手工拼接跨版本文件。

## 模型程序版本 3

模型程序版本 3 将所有变量的逻辑 dtype 纳入规范描述、布局和完整身份；effect 的 unit/description 与表达式推断类型随 Rust 计划保存。

模型程序闭包包含 `prepared_resources.json` 文件角色、`program_key` 和 `model_program_version=3`。准备资源引用源资产及数学数组；数组与字面量、默认值共用模型资产存储。编解码只恢复已存在的系数、节点与布局，不重新求样条，不导入原 Python 建模模块或生成提供者。

恢复时按既有计划构造规范描述，校验完整程序身份与设置、实际布局及准备资源一致。模型身份计算由 `model/_identity.py` 统一定义，准备流程生成，codec 校验；产物层不导入 compiler。底层计划身份与模型程序身份不互相替代，effects 的实际槽位进入模型身份。

缺少版本 3 闭包的旧模型程序明确要求从声明重新生成；`open` 仍可读取支持的外层清单和拓扑。读取不会隐式运行准备或使用当前算法补齐旧结果。模型程序保存格式与 Rust 计划编码版本分别管理，不要求改变计划数学或迁移底层 Rust 算法。

## 目标程序版本 2

`TargetProgram`、`TargetDescription`、`TargetKind`、`EntryContract` 与 `ArgumentContract` 归 `artifacts/target.py`，公共导入入口为 `fly_ruler_core.artifacts`。模型层不拥有目标；目标读取器不依赖 codegen 选项，也不构造 `CompileOptions`。`description.prune_unused` 和 `description.block_modes` 是有效生成事实；历史表示请求、提供者修订和工具链记录留在生成来源与产物元数据中。

目标 metadata 保存 `target_program_version=3`、`execution`、`optimization` 与完整的 Block 生成决策。恢复目标直接解码这些事实，不重新执行生成策略；缺少有效优化事实的旧目标需要从 `artifacts.read_program` 恢复模型后重新生成。`CompilationReport` 只属于当次操作，从路径恢复时为 `None`。执行契约关联完整 `program_key`，逐入口记录实际可用性、入口符号、参数顺序、输入输出空间、规范形状、共享输入形状、数值类型和时间条件。变量只引用规范空间，不重复维护变量清单。读取时校验契约与模型布局、批量大小一致，同时校验保存的完整 layout 和 effects ABI。

旧生成目标（包括版本 1）不能绑定，因为其源码引用了原数值内核路径或旧结果协议。若其模型程序为当前版本 3，可用 `artifacts.read_program(path)` 恢复数学事实，再用 `compiler.compile(program, target=...)` 生成新目标；模型闭包本身早于版本 3 时，应更新声明后重新 prepare。该边界不改变外层 manifest 或 Rust 计划版本。

## 内容身份覆盖实际模型

内容身份覆盖规范 IR、计划、模型设置、默认值、资产、有效算子要求与目标生成输入。两个模型即使名称和设置相同，只要方程不同，就不能共用目标数值代码。例如初态为零、输入为 1、dt 为 0.02 时，`x_dot=2u` 与 `x_dot=3u` 一步分别得到 0.04 与 0.06，保存、恢复和共享导出缓存必须保持这个区别。

系统身份来自规范 IR 与载荷；计划身份包含 Rust 编译实现；后端程序进一步包含模型设置、生成选项、目标、lowering 和模板实现。`prune_unused` 决定活调用集合，只有实际保留的用户算子实现修订参与目标身份。生成目标需要的提供者由调用方显式注册；恢复已有目标只检查其真实运行依赖，产物不会导入任意提供者代码。自定义 backend 的外部实现不自动全部进入内置指纹；实现更新应使用可区分的 backend 身份或明确刷新产物。

native 身份还包含平台、Python ABI、固定 batch size、线程与构建类型、资源模式、denormal 策略及工具链输入。交付目录、构建并发数、终端颜色和日志详细程度不改变模型数学身份。工程缓存身份不含最终输出目录；复制后生成的路径提示必须指向本次交付目录。

effects 的扁平 ABI 按完整公开路径的字典序分配，包含系统级路径提升与递归子系统，不依赖 HashMap 遍历或用户声明先后。目标身份还记录实际 effects 的 path/start/size/dim，因此在当前闭包中保留的不同历史 Rust 布局也生成不同目标与 native 模块名。

生成目标的 metadata 保存 `effects_layout`，读取与运行绑定核对其是否等于模型描述。在模型程序版本 3 内，存在 effects、却缺少该身份的执行目标必须重新生成；不通过改列名或重新排序返回数组掩盖错配。可以先 `artifacts.read_program(path)` 读取其模型，再用 `compiler.compile` 生成新目标。模型程序版本 3 内没有 effects 的目标不因缺少该标记而失效；更早的模型程序外壳仍受版本 3 闭包要求约束。

表达式根使用 DAG v1 拓扑节点表，保留共享引用而不展开表达式树。编号按结构生成、关键字排序、会话 `expr_id` 不进入规范身份。格式细节见[编译资源章节](15-compilation-resources.md)。

## 编排与通用存储的边界

`compiler/_identity.py` 从声明规范形式、Rust 编译实现、模型、目标与工具链输入组装阶段身份；`compiler/_generation.py` 决定目标的 reuse/refresh/readonly 策略并调用生成、构建与发布。`compiler/_native.py` 执行工具链探测和 CMake。`projects.py` 拥有工程身份、生成、缓存与交付流程。

`artifacts/store.py` 只定位给定 kind/key，提供内容键、锁、文件完整性和清单读写；它不接收 builder、不选择计划版本、不探测工具链，也不执行生成回调。`artifacts/_publication.py` 提供通用暂存、原子提交、闭包复制和规范模型序列化，不导入 compiler、codegen 或 runtime。完整模型保存直接使用模型的 SourceAssets，不经过目标活资产筛选。

## 操作环境决定存储位置

`OperationContext(store=..., cache=...)` 显式决定本次操作的缓存位置；来源对象不是 store 配置。`reuse` 有效命中则复用、缺失或缓存损坏则生成；`refresh` 强制重新生成；`readonly` 仅允许命中，要求显式 store。`store=None` 使用操作持有的临时产物，不是没有身份或没有文件的另一套执行路径。

物理缓存采用 `v2/<模型分组>/<kind>/<完整内容键>` 的阶段并列目录，内容键保留完整 64 字符。原模型名保留在 metadata，目录名经过保守规范化。依赖以 manifest 相对引用表达，不从目录层次猜测。调用方通过返回路径或 `Artifact.file(role)` 定位文件，不手工拼接缓存内部目录。

Windows 文件操作规范化绝对路径，日志和公开路径保留普通形式；CMake/MSVC 与 CasADi C 发射使用短工作目录。持有 `.pyd` 的进程退出前，不应删除对应缓存；Python 对象释放也不保证 DLL 已卸载。

## 只读、恢复模型与运行绑定分开

```python
from fly_ruler_core import runtime

from fly_ruler_core import artifacts

reader = artifacts.open("saved-target")
description = reader.describe()
topology = reader.topology()
program = artifacts.read_program(reader.path)
model = runtime.bind("saved-target")
```

`open` 校验清单边界；`describe` 读取描述投影，`topology` 只定位并校验拓扑角色，不读取计划、独立资产、生成源码或 DLL。Graph 直接使用这条轻量路径；构建目录自动发现属于 std Graph，不属于 core 格式解释层。

`read_program` 解码既有 Rust plan、恢复模型数值设置和所需资产，返回可再次生成目标的 `ModelProgram`。它不执行生成代码，也不建立 backend 运行对象。读取描述、恢复模型、恢复执行是不同深度的操作，不能用一次完整加载替代全部需求。

`runtime.bind` 只接受目标程序或其路径。backend device/dtype、native batch size 与 denormal 策略来自保存目标，不允许加载时覆盖模型设置或偷偷重新编译。CasADi 直接反序列化共享 `function_graph.casadi`；NumPy、JAX 恢复生成模块；native 加载已编译扩展。JAX 模块恢复不是 XLA executable 恢复，首次显式 JIT 需独立计时。

自定义后端使用 `runtime.bind(target_or_path, backend=backend.runtime_factory())` 显式提供实现；这个参数绑定保存目标所要求的后端，不是更换编译目标。运行绑定按 `requirements.runtime` 检查真实依赖和目标环境，不把模型再生成需求当作运行前提。native 二进制依赖平台、Python ABI 与动态库；可读描述或可重新生成模型不等于该二进制能在任意平台执行。

## 描述区分再生成与运行要求

`reader.describe()` 与工程的 `flyruler_model.json` 使用同一描述投影：

| 字段 | 含义与使用时机 |
| --- | --- |
| `requirements.generation.operators` | 计划中的算子调用；从模型程序或因资源绑定重新生成表达式时检查相应提供者与生成能力 |
| `requirements.runtime.operators` | 恢复 Python 生成模块时需要绑定的真实提供者要求；完全降低的 CasADi/native 目标以及 C++/PX4 工程为空 |
| `requirements.runtime.environment` | backend、backend_options、target、batch_size、platform、machine、python_abi 等已记录运行环境要求 |
| `functions` / `execution.entries` | 已生成入口的同一执行契约投影；纯模型程序没有目标入口，只有 model_capabilities |
| `generation_provenance` | 原始表示策略、工具链和提供者来源，不作为运行时请求重新解释 |
| `target` | 实际目标配置；C++/PX4 保留 project_name、module_name（适用时）、resource_mode、denormal_mode，其他目标按其配置记录 |

完全降低的目标从保存的函数图或二进制恢复执行，不因历史算子调用要求重新注册提供者。读取模型程序后再次编译或导出，按生成需求检查；向导出入口传入已有 CasADi 目标程序时，可以按下述条件复用保存图，不能把这一能力外推到所有 native 目标。

## 保存完整闭包

```python
from fly_ruler_core import runtime

from pathlib import Path

from fly_ruler_core import artifacts

saved: Path = artifacts.save(model.target_program, output_dir="saved-target")
model_copy = runtime.bind(saved)
artifacts.save(model.program, output_dir="saved-program")
```

`save` 接受 `ModelProgram` 或 `TargetProgram`，返回目的目录的 `Path`。运行实例通过 `.target_program` 提供已有目标，通过 `.program` 提供可再次生成的模型；不要把运行实例当作保存对象。保存不记录当前仿真 `x/xd/u/p`，不是 checkpoint。

保存将清单声明的依赖闭包带入目的目录，不能留下指向原缓存或临时目录的引用。接收方移走原 store 后仍可读取描述、恢复执行或再次生成支持的目标。大型数组使用 NPZ，加载禁止 pickle；模型默认值与固定资源都沿现有 payload 描述保存，不根据默认零值推断结构。

写入采用目的目录旁的 staging，完成文件后发布清单，再原子替换目录。`overwrite=False` 拒绝覆盖非空目录；替换失败应保留原交付物。缓存同键发布使用锁，在锁内复查命中，读者不应看到清单引用半份文件。

## 工程导出

`projects.export(program_or_target, target=CppTarget(...)或Px4Target(...), output_dir=...)` 返回 `SourceProject`。导出单点调用现有 codegen，并统一生成部署描述、默认初始化数据和变量布局。描述的 `defaults` 保留显式声明，`initial_values` 给出按零填充规则补齐的完整 `x/xd/p` 向量；`model_capabilities` 描述模型能力，`functions.<入口>.available` 才说明当前交付物真正提供的入口。C++/PX4 目前不提供 flow，因此其 available 为 false。下游不从头重建这些模型事实。数值模板、现有 C 符号与资源 ABI 仍由稳定生成器负责。

仅 CasADi `TargetProgram` 可以直接复用保存函数图。选中图没有活资源，且没有元素数大于零的固定 literal 载荷时，导出不重新解析表达式，也不要求原算子提供者。存在这些载荷时，native 资源绑定需要重新 lowering，仍须注册匹配提供者并满足 `codegen` 能力。native `TargetProgram` 不属于这条图复用入口。复用目标的有效裁切选择与实际 Block 表示；不重新解释历史 auto 策略或原请求。工程从来源模型程序写入规范模型源闭包，生成 C 时消费已有函数图，不绑定数值 runtime。图中实际外部函数若不能生成 C，仍由 CasADi 发射器报错。

`SourceProject.output_dir` 是工程路径，`build_hint` 是目标构建入口，`artifact` 描述工程清单，`compilation_report` 记录生成过程。C++ 使用 CMake；PX4 在 PX4 checkout 中构建。源码工程可以脱离 Python 构建，不表示新增了无 Python 的模型编译引擎。

## 关键不变量与验证

- 数学内容不同必须产生不同目标身份；相同身份不依赖交付目录。
- 模型设置、目标生成选项与操作环境各自归属明确，加载不覆盖保存目标。
- 只读描述不导入执行依赖；完整运行绑定仍校验对应文件和环境。
- 保存后的依赖闭包不引用原 store；默认值、资产、变量描述和布局一致。
- 失败发布不破坏已有交付物；用户旧缓存不被自动清理。

新增行为应通过保存后搬迁、冷进程读取、实际数值执行与工程构建验收。仅检查清单文本或配置字串不能建立这些性质。窄命令和测试归属见[诊断与开发验证](12-diagnostics-verification.md)。

## 相关页面

- [编译与计划](03-compile-plan.md)：模型准备与 Rust 计划
- [后端 lowering](09-backend-lowering.md)：目标生成及稳定生成器协议
- [运行时与产物](05-runtime-artifacts.md)：变量视图、运行函数与所有权
- [系统架构与阶段契约](19-system-architecture.md)：完整接口、所有权与单向依赖
