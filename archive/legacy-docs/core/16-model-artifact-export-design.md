# 编译、产物与工程导出重构设计

[系统架构与阶段契约](19-system-architecture.md)定义三个交接对象、数据所有权与模块依赖的目标架构。本章的具体实现入口与早期设计分工分别按其上下文阅读；目标职责以该架构章为准。

本文定义 Python 编排与产物生命周期的目标架构，不替代[现行编译链](03-compile-plan.md)、[运行接口](10-runtime-abi.md)和[产物格式](11-artifact-lifecycle.md)说明。重构采用破坏式切换：迁移受影响的公共调用，删除旧入口，不新增转发入口、兼容加载器或双轨实现。

阶段内部的模型事实、产物发布与生成/绑定进一步收敛，见[阶段化整理与 Torch 撤回设计](17-stage-pipeline-design.md)。

## 目标与范围

使用者从明确的产物路径读取模型事实、恢复已有目标程序，或调用 Python 编译实现生成支持的新目标；这些操作都不需要重新构造 Compiler 对象。模型设置、目标生成设置、操作环境各有唯一 owner，保存物携带完整依赖，工程导出不再由 ROS2 等下游补写布局和初始化逻辑。

| 范围 | 处理方式 |
| --- | --- |
| `compiler/` | 拆开设置、准备模型、生成目标和编译报告，删除 Compiler 类的混合公共入口 |
| `artifacts/` | 统一身份、只读打开、闭合保存、目标恢复、校验与缓存发布 |
| `runtime/` | 分离模型数据、运行实例、变量视图和重型检查；保留稳定生成器使用的函数协议 |
| 根级 Python 文件 | 逐项归属编译、产物、运行或共享基础能力；清理循环导入与重复序列化，不按目录数量机械搬文件 |
| `api/`、`integrator/`、`rust/` | 稳定区：不重写、不搬迁、不修改内部实现；通过现有入口接入 |
| `codegen/` | 数学、lowering 与模板保持稳定；仅允许恢复已有 CasADi 图后派生目标的最小接缝，区分直接复用与确需重新 lowering 的路径 |
| std、Graph、Plot、模型与 SDK | 仅迁移受影响调用和产物读取方式，不重写其业务算法或界面 |
| 独立无 Python 编译器 | 不在本设计实施范围，不提取 Rust codec、不新增 C++ CasADi 引擎、不迁移 lowering |

旧公共编排入口和旧产物格式退出；`codegen` 使用的 `runtime.functions`、BackendGenerator、目标数据和资源协议保持稳定。派生目标接缝仅允许复用已有 CasADi TargetProgram 的保存函数图，并在活资源或非空 literal 载荷确需重新 lowering 时请求生成提供者；不复制数学实现、不改变模板、积分器或 Rust。

## 已知摩擦与设计约束

重构前 `Compiler.load` 已是静态入口，Graph 已经可以直接消费 artifact path；不能把两者描述成必须先构造 Compiler。实际摩擦是完整读取、环境检查、执行绑定和再次导出耦合，以及同一 CompilerSpec 在声明输入和已编译模型输入时生效字段不同。

产物身份必须覆盖数学内容。回归例使用同名、同设置的两个模型 `x_dot=2u` 与 `x_dot=3u`，初态为零、输入为 1、dt 为 0.02；共享导出缓存后分别必须得到 0.04 与 0.06，不能因 metadata 相同复用数值代码。身份修复先于依赖该身份的新缓存与保存实现。

## 核心对象与所有权

| 对象 | 定义与内容 | 不持有 |
| --- | --- | --- |
| 模型定义 `ModelDefinition` | 现有封口 IR 及其声明数据；复用 Rust builder/plan，不另建数学 IR | 缓存、编译会话、后端运行句柄 |
| 模型程序 `ModelProgram` | 现有计划、数值设置、布局、有效初始化数据、资产和算子要求的不可变 Python 聚合 | 数值库运行对象、Compiler、仿真状态 |
| 目标程序 `TargetProgram` | 一个模型程序与一个确定目标的生成文件、能力、运行要求及来源记录 | 活动 DLL 句柄、当前设备会话、编译器 |
| 运行实例 `RuntimeInstance` | 已绑定的目标函数、后端运行对象、求值工作区和资源 owner | 原声明脚本、store 配置、当前仿真状态 |
| 源码工程 `SourceProject` | 既有 codegen 生成的完整源码树及部署描述、目标配置 | ROS 生命周期、设备进程托管 |

ModelProgram 只是稳定数据的聚合，不是新的后端无关执行引擎。计划编码仍使用当前 `_core` 能力；恢复执行仍允许依赖 Python、CasADi、NumPy/JAX 和匹配的 native 扩展。描述可读取、目标可运行、模型可重新生成是三种不同能力。

运行实例可以共享不可变描述与资源；可变求值工作区不能跨并发调用共享。调用方继续持有 `x/xd/u/p`；保存模型不等于保存运行 checkpoint。

## 四个 module

```mermaid
flowchart LR
  definition["现有声明 IR"] --> compilation["编译 module"]
  compilation --> program["ModelProgram / TargetProgram"]
  program --> artifacts["产物 module"]
  artifacts --> read["只读描述 / Graph"]
  artifacts --> runtime["恢复运行实例"]
  program --> projects["工程导出 module"]
  projects --> stable["现有 codegen"]
  stable --> output["SourceProject / ROS2 adapter"]
  compilation --> store["Store module"]
  artifacts --> store
  projects --> store
```

| Module | 公共 interface | implementation 与限制 |
| --- | --- | --- |
| 编译 | 准备模型、生成确定目标 | 调用既有 Rust 计划与 codegen；不保存用户状态，不隐式生成另一目标 |
| 产物 | 打开描述、保存依赖闭包、读取模型程序、恢复运行 | 文件读取与运行绑定分开；读取不导入后端或要求算子注册 |
| 工程导出 | 从完整模型程序导出确定源码工程 | 单点调用既有 codegen，统一部署描述；不在新 module 复制积分器、模板或资源 lowering |
| Store | 计算内容身份、定位、查找、锁与原子发布 | 物理位置只由本次操作环境决定，不从来源 kind 推断 |

接口深度来自对默认值、资产闭包、目标要求和失败语义的统一处理，而不是把旧函数再包一层。Graph 与 ROS2 是实际消费者，不为假想目标引入额外插件架构。

## 设置拆分与公共入口

### 三类设置

| 类型 | 字段 | 归属与持久化 |
| --- | --- | --- |
| `ModelSettings` | dt、积分器、SO3 积分器 | 随 ModelProgram 保存；生成目标、运行绑定和导出不得覆盖 |
| `CompileOptions` | 裁切、CasADi Block 生成策略 | 记录生成决策并参与相应目标身份 |
| `OperationContext` | 可选 store、缓存模式、verbosity、color | 本次执行，不进入数学语义；不随模型自动恢复 |

默认值、单位、流形、离散候选 start/end 采样阶段属于模型定义。dtype、native 资源模式、denormal 策略等影响目标实现的选择归目标配置，并进入目标内容身份。构建并发、日志颜色、输出目录不改变模型身份。

### 编译 interface

公共调用按准备、生成、保存与运行绑定分开：

```python
from fly_ruler_core import (
    CompileOptions,
    ModelSettings,
    OperationContext,
    artifacts,
    compiler,
    projects,
    targets,
)

program = compiler.prepare(
    definition,
    settings=ModelSettings(dt=0.02, integrator="rk4", so3_integrator="rkmk"),
)
target = compiler.compile(
    program,
    target=targets.numpy,
    options=CompileOptions(prune_unused=True),
    context=context,
)
artifacts._save(target, output_dir=target_dir)
```

`prepare` 负责组织现有计划、settings 与描述；后端专属活根分析继续由现有 codegen 承担。不得为实现这个分步 interface 重写 Rust 规划器或生成器数学实现。一次 prepare 不代表所有后端已经生成或运行依赖已经满足。

删除 `Compiler`、`CompilerSpec` 的公共编排入口，以及其 save/load/inspect/convert/export 方法；目标转换统一为对 ModelProgram 再次调用 `compiler.compile`。不把运行数组转换误当作目标编译。`api/` 的数学声明实现与语义保持不变；DSL 使用者改为显式导入 `fly_ruler_core.api`。根 `__init__` 不再主动导入 DSL/Rust，也不使用动态属性维持旧根导出。

### 路径 interface

```python
from fly_ruler_core import runtime

reader = artifacts.open(path)
description = reader.describe()
topology = reader.topology()
program = artifacts._read_program(reader.path)
model = runtime.bind(target_path)
```

- `open/describe/topology` 只读取清单及所请求的描述，校验实际消费的文件；不加载 DLL、生成 Python、数值库或 provider。
- `_read_program` 才解码计划与所需资产，可依赖 `_core`；不能把这一要求传播给 Graph。
- `bind` 消费一个确定目标，不接受更换编译目标的参数，不冷编译、不静默 fallback。
- 从路径生成新目标：`artifacts._read_program(reader.path)` 后显式 `compiler.compile`；缺少生成要求时给出阶段化错误。
- 所有权由返回对象持有；临时文件或运行资源不能在 reader 离开作用域后失效。

Python 顶层命名空间不再为了导入只读产物功能而加载整个 DSL/Rust/后端。用显式子模块和类型检查导入拆开依赖，不使用动态属性、monkey patch 或双轨命名空间。

## 产物格式、闭合性与运行恢复

### 语义种类与打包方式分离

语义 kind 采用 `model-program`、`target-program`、`source-project`；规范化声明可作为 model-program 的事实文件。缓存树、独立目录、归档是包装方式，不再用 bundle/program 改变模型含义。

这些是新的公共产物种类；稳定 codegen 当前使用的 system/plan/program/native/project 私有阶段标签和读写协议不因此重命名。新编排在公共产物与既有内部阶段之间组织数据，不能让用户直接依赖内部缓存叶子，也不能为了新命名修改稳定区。公共保存格式只有一个新版本，不保留旧 bundle 的公共兼容加载路径。

独立保存物包含根清单、可独立读取的 topology/layout/settings/initialization、计划、目标程序、必需资源与依赖闭包；原缓存路径只可作为非执行来源记录。保存物搬迁、原缓存删除、原声明模块不可导入时，既有目标仍按声明要求恢复。产物不自动打包 Python 解释器、数值库或第三方 provider。

默认向量统一复用现有打包规则：显式默认优先，其余按当前零填充规则；同时保留 `has_default`，不把零填充冒充声明默认，不自行归一化姿态。描述与执行均使用同一布局、相同顺序和相同资产。

新清单明确列出文件角色、相对位置、内容身份、实际提供的函数、运行与生成要求、平台/ABI 条件。外层清单使用 schema 7 / layout_version 2，不能用未知字段容忍、旧缓存扫描或自动降级替代版本处理。旧格式明确拒绝并要求重生成，不删除用户旧缓存或资产。

### 校验按动作分层

| 动作 | 校验 | 不要求 |
| --- | --- | --- |
| 读描述 | 版本、角色、路径、所读文件完整性 | DLL、完整资产、provider 注册 |
| 读模型程序 | 计划版本、布局、settings、资产闭包 | 数值执行环境 |
| 恢复目标 | 目标文件、实际运行依赖、平台/ABI、资源 | 原 Compiler、未使用的编译 provider |
| 再次生成 | 计划、资源、实际活算子及其生成能力 | 原机器目录、旧终端配置 |

`requirements.generation.operators` 记录模型计划的再生成需求；`requirements.runtime.operators` 只记录 Python 生成模块恢复时实际需要绑定的提供者，完全降低的 CasADi/native/C++/PX4 为空。运行恢复不因历史注册信息要求重新注册；再次编译或导出独立按生成需求检查。`requirements.runtime.environment` 记录 backend、目标与平台/ABI 条件，描述的 `target` 保留实际目标配置。仅 CasADi `TargetProgram` 可以直接复用保存函数图。选中图没有活资源，且没有元素数大于零的固定 literal 载荷时，导出不重新解析表达式，也不要求原算子提供者。存在这些载荷时，native 资源绑定需要重新 lowering，仍须注册匹配提供者并满足 `codegen` 能力。native `TargetProgram` 不属于这条图复用入口。

## 内容身份与缓存发布

身份修复是独立的正确性切片。至少覆盖动力学、默认值、布局、数值设置、固定资源、活算子实现要求与生成 implementation。不能只用名称和 metadata 代表数值程序。

- 定义身份由规范 IR、声明默认值与资源内容决定。
- 程序身份由定义身份、ModelSettings 和计划契约决定。
- 目标身份由程序身份、CompileOptions、目标设置和既有生成器指纹决定。
- 工程身份由模型程序、实际目标设置、描述版本、既有 codegen 与工程模板指纹共同决定；不能只信旧 upstream key。

角色化文件记录在发布阶段形成一次，身份、完整性与闭合保存复用；文件位置、mtime、输出目录、日志和构建并发不参与数值身份。函数图或资产改变必须改变身份；同一保存物搬迁不改变身份。新身份版本隔离原先可能污染的缓存，无需全树删除。

显式 OperationContext.store 是唯一缓存写入位置；未提供 store 时使用受结果 owner 管理的临时工作区，不使用持久缓存，仍形成完整内容身份。最终 output_dir 与缓存位置分开。不再沿 program 父目录推导位置，也不要求输入目录可写。

缓存模式为 reuse、refresh、readonly；readonly 未命中报错。锁、同级 staging、失败保留旧产物与发布恢复继续集中在 Store。新位置规则必须适配现有 codegen 对来源 artifact 的定位要求：由调用编排准备闭合的本次工作产物，不改输入、不复制数学 implementation；定位适配只能使用现有接缝，不保留隐式来源目录规则。

## 工程导出与 codegen 限制

### 工程导出 interface

```python
reader = artifacts.open(model_path)
project = projects.export(
    artifacts._read_program(reader.path),
    target=targets.CppTarget(project_name="plant"),
    output_dir=project_dir,
    context=context,
)
```

工程导出由 `projects.py` 统一调用现有生成器。它从 ModelProgram 组织生成器需要的 CasADi 符号图、计划、默认值与资产，不要求用户构造 Compiler，不允许新导出选项覆盖 ModelSettings。C++/PX4 差别使用既有 target 实现，不新建平行模板系统。

工程导出以现有 codegen 工程产物为数值事实源。恢复已有 CasADi 图后的最小派生接缝可以选择直接复用或按既有规则重新 lowering；不重写表达式、资源数学或模板，不引入新的 NativeCodeTarget、中间代码格式、统一 C ABI 或求值方法命名。

### 部署描述与后续 codegen 缺口

共享描述投影产生 JSON 的模型设置、完整布局、初始化向量、默认值标记、状态配对、提供能力和依赖要求，不在 ROS2 重写序列化。SourceProject 对数值源码仍完整调用现有 codegen。描述中的能力只声明真实生成的入口。

当前 codegen 的 C++ dt 静态入口、C++ 默认初始化入口、flow 函数选择与工作区、模板 README/smoke 修正需要修改 codegen，属于独立的 codegen 扩展范围。现有 continuous/discrete/constrain/observe、flow 的数学语义与命名保持不变。

## core 目录归属与稳定接缝

当前目录按运行阶段分工；旧路径的移除与对象取舍见[阶段化设计](17-stage-pipeline-design.md#目标目录与迁移表)。

| 当前区域 | 职责与边界 |
| --- | --- |
| `model/` | 模型程序、描述、数值设置、默认值与独立源资产；不绑定执行 |
| `compiler/_prepare/_plan.py`、`_identity.py`、`_generation.py` | 分别负责既有 Rust 规划、阶段身份与目标编排；生成选项归 codegen/options.py |
| `artifacts/reader.py`、`codec.py`、`description.py` | 轻量读取、程序恢复与统一描述投影；不创建运行实例 |
| `artifacts/_publication.py`、`store.py`、`manifest.py` | 闭包保存、通用内容键、锁、暂存、校验与提交 |
| `runtime/loading.py`、`python.py`、`casadi.py`、`native.py` | 绑定已有目标源码、函数图或二进制，不调用生成器 |
| `runtime/instance.py`、`batch.py`、`variable.py` | 持有目标和执行资源，提供标量/批量调用及变量视图 |
| `projects.py` | 独立工程导出，不借助数值 RuntimeInstance |
| `targets.py`、`backends.py` | 目标配置、后端扩展契约与内置生成/执行配对 |
| `operation.py`、`runtime/jax_config.py` | 本次操作的报告和调度，以及进程级 JAX 设置；不重述模型设置 |
| `model/operators.py`、`operators/`、`model/assets.py` | 算子数学契约、独立提供者生命周期及源资产管理；分别按生成和运行需求消费 |
| `_filesystem.py` | 共享路径与文件事务原语，不包含模型或后端策略 |
| `__init__.py`、`api/types.py`、`py.typed`、`_core.pyi` | 规范命名空间与类型边界；不保留旧公共入口转发 |

`projects.py` 保持有实际职责的独立模块，不为目录对称增加空包。`codegen/` 与 `integrator/` 的稳定算法由阶段编排消费，不在新目录复制；对稳定区的必要变更独立确定范围和数值验收。

## 下游迁移范围

| 消费者 | 必须迁移的内容 | 保留的业务 |
| --- | --- | --- |
| core 测试、typing、examples | 编译、保存、恢复、目标生成、artifact identity、root imports | 数值、混合时序、资源、算子及并发期望 |
| std 仿真、分析、环境包装、records | 显式 DSL 导入、运行实例/变量视图获取、settings/description 来源 | 算法、数据意义、记录时序 |
| Graph | 明确路径到纯数据 reader；缓存发现与确定读取分开 | 拓扑可视化、可读性不依赖 DLL/资产的契约 |
| Plot | 受影响的模型描述与导入 | 已有 records/呈现能力 |
| quad、GTM、F16、eVTOL | 显式 DSL 导入及模型脚本中的编译、运行、保存和导出调用 | DSL、物理参数、坐标系、冻结轨迹 |
| ROS2 | generate_project 不再接收 Compiler；CLI 用公开 reader 识别 CasADi target-program，恢复其 target_program 后直接 export；其他输入 read_program 后 export | 用户手写 ROS 节点与生命周期、只读观测方向 |
| PX4、proto、stick、viz | 先按实际引用盘点，再迁移受影响入口 | 板级驱动、协议、界面与设备任务 |
| docs 与发行 | 用户/开发文档、生成参考、示例引用、安装与构建入口 | 统一版本工具及未经授权不发布的边界 |

跨独立子仓的修改仍由所属仓完成；不得覆盖现有用户改动。独立环境、Godot、真实设备与跨平台构建各用原有显式入口，不把未执行环境计为通过。

## 阶段 interface 与依赖

本表规定交付顺序和设计依赖；执行状态只在 Itemark 记录。

| 阶段 | 交付 interface | 前置 | 主要验收 |
| --- | --- | --- | --- |
| 身份正确性 | 可靠 bundle/工程来源身份规则 | 无 | 2u/3u 不误命中，默认值与资源变更不复用错误内容 |
| 对象与设置 | ModelSettings / ModelProgram / TargetProgram / RuntimeInstance / CompileOptions / OperationContext | 无 | 类型归属、冻结接缝清单；不含新 IR 或编译引擎 |
| Store | 单一显式 store、三种缓存模式、原子发布 | 身份、对象 | 输入只读、目录搬迁、并发与失败恢复 |
| 产物 | open/read_program/read_target/save、runtime.bind | 对象、Store | 无后端读描述、完整新进程恢复、按阶段校验 |
| 编译编排 | prepare/compile，无 CompilerSpec | 对象、Store、产物 | 已编译设置不可覆盖，已有生成器数值一致 |
| 运行与公共导入 | 轻描述与运行实例拆分、变量/批量语义 | 对象、产物、编译 | 原资源 owner 与执行行为保持，读路径无重后端导入 |
| 工程编排 | projects.export + 共享 JSON 部署描述 | 编译、产物、运行 | 独立工程搬迁后构建运行；不改稳定模板；直接复用已保存图与确需重新 lowering 分别验收 |
| 下游切换 | 各消费者只使用新公共入口 | 编译、运行、工程 | 全部实际引用迁移，删除旧入口，无转发或双轨 |
| 收口 | 新格式与全链路门禁 | 下游切换 | API/示例/文档同步；适用分组结果与环境缺口明确 |

## 验收与实施门

所有行为验证通过公共 interface 和真实产物，不以函数名字符串、mock Compiler、mock codegen 或文件存在代替数值验收。

- 身份反例：同名同配置不同动力学得到不同结果；非零默认值、布局、资源和算子 revision 进入身份。
- 纯读：隔离进程中描述读取不导入 `_core`、数值库、生成源码或 DLL；Graph 保持相同能力。
- 保存恢复：在新进程读取，删除原缓存且原声明模块不可导入，核对默认值、数组形状、时序与连续多步结果。
- 运行绑定：拒绝不匹配目标/ABI，缺 provider 或资源在真正需要的阶段报明确错误，不在只读阶段提前拒绝。
- 导出：在只读输入和显式新 store 下操作，生成工程搬迁后真实 CMake 构建运行，原缓存可移除。
- 编译：不同新编译选项影响正确的目标身份，不覆盖 ModelSettings；numpy/CasADi/native/JAX 仅在各自可用环境执行。
- 下游：盘点 import、调用、文档示例与已保存格式的实际使用，不仅迁移测试 fixture；旧入口明确删除，新旧格式不并行。
- 稳定区：api/integrator/Rust 实现保持不变；codegen 改动仅限已有 CasADi 图恢复后的最小派生接缝，不改变数学、lowering 算法或模板。
