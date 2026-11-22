# 产物类型契约：清单、部署描述与领域对象

同一个保存目录有三种读法：Graph 只取拓扑；部署工具查询步长、变量布局和入口；运行时恢复目标并绑定实现。前两种用法都不需要执行模型。如果目标入口已经损坏，模型计划和资产仍可能足以重新生成目标。类型设计必须保留这几条路径，而不是把“打开清单”变成“证明一切都能运行”。

本章定义[系统架构](19-system-architecture.md)中产物层的接口。Python 调用方用 `ArtifactReader.describe()` 取得只读的 `DeploymentDescription`。现行磁盘格式见[产物生命周期](11-artifact-lifecycle.md)，类型选择遵循 [Python 数据对象规范](../../python-data-models.md)。

## 三种对象回答三个问题

| 对象 | 所在位置（相对 `fly_ruler_core/`） | 数据表示与用途 |
| --- | --- | --- |
| 清单：文件在哪里，如何解释？ | `artifacts/manifest.py` 定义私有索引、文件记录和按种类读取的保存字段；`artifacts/store.py`、`reader.py` 共用索引 | Pydantic 解析版本化 JSON。相对路径、摘要、文件角色和版本是磁盘概念，不成为模型属性。 |
| 部署描述：不恢复模型能知道什么？ | `artifacts/description.py` 定义 `DeploymentDescription` 和读写投影；公共类型从 `artifacts` 导出 | 只读 Pydantic 文档模型直接作为检查接口，复用同义的领域字段类型。文件角色是 `MODEL_INFO`，在源码工程中为 `flyruler_model.json`。它不列举依赖文件，也不代替编译计划。 |
| 领域对象：已准备或生成的模型能做什么？ | `model/settings.py`、`model/program.py` 等拥有设置与模型；`artifacts/target.py` 拥有目标及入口契约，`artifacts/project.py` 拥有工程与 C++ 接口；`artifacts/codec.py` 组织恢复 | 复用 `ModelSettings`、`EntryContract`、`ArgumentContract`、`OptimizationReport`、`BlockRepresentation`、`ProjectDescription`、`CppInterface` 等 dataclass。需要 Rust 计划、数组、文件所有者的对象按原生命周期构造，不交给 Pydantic 序列化。 |

例如，Python 用户可以用 `ModelSettings()` 选择默认步长；恢复模型时，磁盘上的 `settings.dt`、`integrator` 和 `so3_integrator` 必须明确存在。私有设置输入模型检查字段齐备、类型及拼写，再构造 `ModelSettings`；有限正步长等数值不变量仍只在领域对象中实现。这样 `{"dtt": 0.125}` 会在读取设置时指出字段问题，而不会恢复为默认的 0.01 秒。对于字段和必填性已经相同的契约，直接用 Pydantic 的类型适配器读取原 dataclass，不再定义一套同名字段。

## 外层清单只建立文件索引

`manifest.json` 的外层包含 `schema_version`、`layout_version`、`kind`、`key`、`dependencies`、`files` 和 `metadata`。文件角色映射到同一种文件记录：相对路径、非负整数大小、SHA-256 摘要；工程 inventory 复用这一定义。依赖则是**边名到另一份清单的相对路径**，不是文件角色。两者路径规则不同：本地产物文件解析后必须在自身目录内；两个缓存条目间的边可以合法地经过 `..`。

reader 保存一次打开所得的索引快照，按需遍历依赖。共享依赖只算一次，依赖环和同一角色指向不同文件是错误。按角色取文件只核对所取文件的内容；完整恢复或复制工程才核对整个闭包、inventory 的覆盖以及实际文件。索引快照不承诺磁盘文件以后不会改变，新一次打开或交付不能沿用先前的完整性结论。

`metadata` 在磁盘上维持既有形状。索引只要求它是 JSON 对象；内部解码器按操作选取相关字段，再依 `kind` 和段版本严格解释。封闭字段拒绝拼错的键、缺少的必填值和错误的类型；**解释模型段时不把共用外层中的目标字段当成未知字段**。未解释的 JSON 留在文件接口内部，不作为运行或导出接口传递。调用方需要文件时使用 reader 或 `Artifact.file(role)`；需要模型或目标事实时使用部署描述、`TargetProgram.description` 或 `SourceProject.description`。公开迁移不再保留让业务代码自行解释的 `reader.metadata` / `artifact.metadata` 字典旁路。

| 种类 | 类型化读取的事实 |
| --- | --- |
| `plan` | 内部准备缓存的名称、资源准备版本和计划文件；不是可交付的完整模型程序。 |
| `model-program` | 模型版本、名称、`plan_key`、`program_key`、数值设置；布局、资产、准备资源和计划按角色定位。目标及工程也保存可独立读取的模型部分。 |
| `target-program` | 目标版本、effects 槽位顺序、实际入口、优化与 Block 决策、已保存的算子要求；Python 目标保留可扩展的 backend 名称和选项，native 另有有效资源/浮点配置及宿主 ABI，固定 batch 才有正批量大小。 |
| `source-project` | 工程版本、来源身份、执行与生成事实；区分独立 CMake 工程和 PX4 模块的目标、资源、构造及链接要求，不要求部署主机匹配生成机的 Python ABI。 |

外层 schema 8 / layout 2、模型与目标程序版本 5、工程版本 4、执行契约版本 1 是独立的解释条件。类型化沿用当前合法文件的字段名、文件角色和身份投影；不因改 Python 返回类型而换磁盘版本。如果改变必填字段含义、身份编码或不能再读现行合法文件，应单独处理相应格式版本，而不是借 Pydantic 默认值转换旧文件。

## 发布的是生成结果，不是编译请求

`compiler/_identity.py` 与工程编排根据请求、来源模型、工具链等输入算缓存键；codegen 向编排交付文件角色和**实际生成**的类型化事实。目标草稿交付入口、Block 决策和活算子要求；工程草稿直接交付 `ProjectDescription`。编排补齐自己拥有的优化结果、身份和来源，将确定的事实传给发布器，而不是让各阶段改写同一个 metadata 字典。写入器从这些对象分别投影 manifest 与部署描述，在暂存文件齐全后最后发布清单。

`operators` 拥有算子声明与提供者匹配的规则。保存的调用路径、数学定义、属性、导数阶数、backend、revision 和所需能力随目标描述交付；解析声明不查提供者注册表。仅用于追溯的生成请求（如历史 `casadi_options`）可以保留为 JSON 值；已生成目标以实际入口和决策为准，不用当前策略重新解释历史请求。报告耗时、临时路径、函数和工作区不写入这份契约。

例如，搬迁后调用 `target = artifacts.read_target(path)`，即可读取 `target.description.operator_requirements`。每项是 `operators.OperatorRequirement`，其中 `revision` 表示生成时选中的实现，`required` 表示该调用需要的能力。恢复时对照计划检查路径、数学定义、静态实参和导数阶数；NumPy/JAX 的绑定再用这些对象选择工厂。对于 native 目标，`description.native_options.resource_mode` 是交付设置，`description.abi.machine` 是保存的机器架构。机器不同不妨碍恢复；只有加载扩展才要求匹配。

## 部署工具读取同一份描述

用 `artifacts.open(path).describe().settings.dt` 读取模型步长，单位为秒。需要向 CLI 或其他语言发 JSON 时，调用 `description.to_json()`；不遍历领域对象的全部字段。描述保存完整路径、空间及变量切片、状态配对、显式默认值、完整初始向量和分析结果。空间名、变量路径等动态键映射到具体值类型；嵌套记录不以可写字典暴露给 Python 调用方。初值中的非有限浮点数在 JSON 中用三个字符串表示：`"NaN"`、`"Infinity"` 和 `"-Infinity"`。这样 C++ 和 HTTP 客户端都能用标准 JSON 解析；Python 描述把它们读回为浮点数，有限值仍是 JSON 数字。

纯模型的 `model_capabilities` 描述数学能力，不虚构目标入口；生成目标的 `execution.entries` 则描述实际可用的五类入口、符号、形状和时间语义。`requirements.generation` 回答重新生成需要什么，`requirements.runtime` 只列运行此目标需要的实现和环境。例如，已降低的 CasADi 图可以在没有原算子提供者时复用，重新 lowering 确实需要该提供者时才报告缺失。

Graph 只取 Rust 拥有的系统 IR，不为显示拓扑引入 Python 版 IR 类树。ROS 2 的 Python 生成器直接读 `SourceProject.description.cpp` 与 `library_target`；C++ 节点读取工程随附的 JSON，核对安装清单的工程键、部署描述的模型键和计划键，以及描述中的链接目标与实际链接库是否一致。同一模型导出的两个不同工程也不能混装。只读 HTTP 客户端继续允许透传合法 JSON，无需安装 core。部署描述使这些消费者共享字段含义，不要求跨语言消费者共享 Python 依赖。

## 校验归属取决于所做的操作

| 操作 | 在此处检查 | 不作为该操作的前提 |
| --- | --- | --- |
| 生成、发布或保存 | 由领域对象建立有效事实；发布器核对文件角色、文件归属与清单记录；闭包可搬迁，失败不替换原交付 | 不创建运行实例 |
| `open` / `topology` / `describe` | 打开时检查索引格式和外层版本；访问时检查所选角色的唯一性、文件大小和摘要；描述还校验其公开字段 | 不解码计划、不装载 DLL 或后端 provider；其他执行文件损坏不妨碍读拓扑 |
| `read_program` | 读取模型段和所需角色，恢复计划、资产和准备资源，派生布局与身份，核对保存的名称、布局和 `program_key` | 不需要目标执行版本有效、原声明回调或生成提供者 |
| `read_target` / `read_project` | 验证完整闭包；对照来源模型核对执行身份、入口参数/结果形状、effects 顺序、优化根及声明；工程另核对 inventory、限定 C++ 名称及构造方式。生成与恢复共用同一个领域构造入口 | 不加载目标代码，不按本机环境改写保存事实 |
| `runtime.bind` / 重新生成 / 安装后启动 | 绑定时匹配当前 ABI、实际 provider 名称、选项与修订；重新 lowering 时核对生成能力；节点启动时发现描述与已链接模型混装 | 不重新解析 manifest 字段，不以执行环境要求阻止轻读或恢复模型 |

格式错误应定位到清单或文件角色与字段，例如 `metadata.settings.dt`；文件损坏指出角色和文件；目标与模型不一致指出入口、变量空间或身份。三者的处理方式不同：缺少执行实现可以补环境，损坏的目标可用完好的模型重新生成，缺失模型设置则不能用当前默认值修复。
