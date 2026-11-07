# FlyRuler 工作区规范

FlyRuler 是飞行器建模、仿真、控制与可视化的多仓工作区。本文件只定义跨仓规则；各 Git 子仓的规则只补充本地事实与边界。

## 项目用途

- **约定**：主仓管理统一四件套、quad/F16/eVTOL 三模型、`docs/` 与 Itemark；GTM、proto、PX4、fly_stick 和 viz 保留独立子模块，提交在实际所属 Git 仓完成。
- **必须**：修改前读取最近作用域的 `AGENTS.md`；子目录规则只补充或具体化上级规则，不得与上级冲突。
- **约定**：AGENTS 条目使用 `- **必须|禁止|允许|默认|约定**：…`；索引使用 `- `路径` —— 回答的问题`。长篇解释和历史过程放在索引指向的文档。
- **必须**：根 `AGENTS.md` 不超过 120 行；子仓 `AGENTS.md` 只写本仓独有内容且不超过 30 行。
- **约定**：子仓文件使用“标题 + 一行职责说明 + `## 事实源与入口` + `## 本目录特有边界`”结构。
- **禁止**：子仓重复跨仓约束、复制上级条目或将实验性建议写成强制规则。
- `README.md` —— 工作区总体架构、子仓职责与开发命令
- `docs/index.md` —— 文档站首页与分类导航

## 事实、术语与工作追踪

- **必须**：Itemark 管理关键架构事实、术语的摘要索引及唯一工作状态；完整说明在 `docs/`，实现证据在源码、配置与测试；记录在 `itemark-records/items/`，类型与域声明在根 `itemark.toml`。只记能解释系统组织方式的架构级事实，粒度判据见 `itemark-records/README.md`。
- **约定**：新增前先 `itemark search <关键词>` 查重，再用 `itemark add --kind fact|term|work --group <域>`；`--group` 取根 `itemark.toml` 声明的子仓/子系统域。
- **必须**：事实记录的 `source` 写仓库相对可核路径、`官方:` 前缀或 `http(s)://` 链接；来源未落实时 `source_kind = "待核"` 且 `verification = unverified`。
- **约定**：术语记录只写一句 `## 定义`；同一概念只保留一条记录，别名写进 `aliases`。
- **必须**：今后的开发工作事项用 `work` 记录管理，不再新增过程追踪文档；既有过程记录按本轮迁移方案归档，归档不进入正式文档的导航、搜索、构建或示例执行。
- **约定**：提取粒度、来源写法与域归属见 `itemark-records/README.md`；记录维护为人工操作，不引入额外工具。
- `itemark-records/items/` —— 已录入的事实、术语与工作事项
- `itemark-records/README.md` —— 事实/术语记录的粒度与写法

## 工具链与验证

- **必须**：进入目标子仓后运行 `just --list`，以该子仓 `justfile` 为命令事实源。
- **约定**：recipe 使用 kebab-case 和动作优先命名；标准入口为 `setup`、`fmt`、`check`、`test`、`build`、`pre-commit`。
- **约定**：先跑最窄相关检查与测试，再跑适用的项目级入口；Godot、HITL 和跨平台 native build 使用显式环境目标。
- **必须**：根级校验通过 `just check-packages`、`just check-models`、`just check-toolkit`、`just check-docs`；分组测试使用对应 `test-*` recipe。SDK 独立环境显式使用 `check-sdk/test-sdk`，Godot 使用 `*-viz-sensitive`。
- **必须**：新增行为有回归测试；公共 API、数值模型或协议变化同步下游实现与文档。
- **必须**：准确报告未运行或失败的验证，不把计划或推测写成测试结果。
- **必须**：包版本号只由各包的 `just set-version X.Y.Z` 修改，不手工编辑版本字段；fly-ruler 的 tag 校验与根 `just check-versions` 使用同一脚本 `packages/fly_ruler/scripts/version.py`。
- **必须**：`AGENTS.md` 由人工维护，改动后自查条目语法、行数上限与上级边界一致性，不依赖自动检查。

## 本项目约束

- **禁止**：未经用户要求禁止使用 subagent。
- **禁止**：未经用户要求创建分支、提交或推送；不覆盖工作区或子仓中的既有用户修改。
- **必须**：提交标题使用 `类型(范围): 说明`，说明尽量用中文；类型按改动选择 `feat`、`fix`、`docs`、`refactor`、`test`、`build`、`chore`、`perf`、`ci` 或 `revert`，范围使用组件或工作区名称（如 `core`、`std`、`graph`、`docs`、`workspace`）。
- **禁止**：提交密钥、账号、个人路径或未获授权分发的资产。
- **必须**：Python 类型使用 3.12+ 语法；核心路径不使用 `Any`，第三方无类型边界集中并显式转换。
- **禁止**：普通业务代码使用 `getattr`、`hasattr`、monkey patch、无类型 duck typing、静默 fallback、兼容 shim、宽泛异常捕获或吞异常。
- **必须**：优先使用显式属性、`Protocol`、dataclass、`Literal`/`Enum` 和穷举分支；一次性直线逻辑不提取私有 helper。
- **必须**：核心数学与物理算法写清推导依据，并在 `docs/` 给出相应原理和推导。
- **必须**：Markdown 没有新段落时不因行宽换行；文档修改保持原结构并检查标题与表格完整性。
- **必须**：阶段性工作及时报告发现、下一步和结果；长任务记录计划、已完成事项、未决问题与被推翻的判断。
- `CONTRIBUTING.md` —— 开发、测试、文档与发布规范
- `RELEASING.md` —— fly-ruler 的版本、门禁、tag 与发布后核对流程
