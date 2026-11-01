---
id: IM-235
kind: work
group: workspace
title: 保存退役Studio分支的历史记录
status: done
completion_note: 已保留退役Studio分支原始记录快照；冲突编号保留在历史文本内，不覆盖main记录。
completion_evidence: 本记录“分支历史快照”包含提交4931ca5中的原始记录路径和全文；退役操作见IM-232。
---

## 目标

保存已退役 Studio 分支的工作与架构记录，避免分支删除后丢失历史；不把分支上与 main 冲突的 IM 编号导入当前索引。

## 验收

原始记录按原路径和内容保存在本记录的代码块中；原编号仅表示当时分支的编号，不复用 main 的同名记录。退役操作与新 Graph 工作见 [[IM-232]]。

## 分支历史快照

来源：Git 提交 `4931ca5038835de7b97611ed15a921676cfc7368`，原分支 `feat/studio-ide-workbench`。

### `itemark-records/items/IM-160-合并Graph与Plot为FlyRulerStudio.md`

````markdown
---
id: IM-160
kind: work
group: workspace
title: 合并Graph与Plot为FlyRulerStudio
status: done
completion_note: 已保存实验性 Studio 工作台代码、独立构建和验证入口；按用户要求撤回根 README、CI 和正式文档的 Studio 入口迁移，Graph/Plot 仍独立。
completion_evidence: packages/fly_ruler/studio；packages/fly_ruler/tests/tools/test_installers.py；本轮 Studio just pre-commit 完整通过：56 项前端、33 项 Deno、1 项 Python、4 项二进制、3 项浏览器回归。
---

## 目标

实施用户确认的浏览器Studio：多资源选择、Dockview文档分屏、GridStack绘图预设与缩放、独立多脚本、仿真数据到模型追溯、工作区保存和统一命令。

## 验收

多目录同名数据隔离；多文档状态独立；真实拖拽缩放与九宫格；精确单向追溯；脚本失败与覆盖确认；快照导入和Python原始数据导出；统一二进制及适用toolkit/docs门禁。

## 当前下一步

保留实验性 Studio 代码；完成度不足，暂不接管根 README、CI、正式文档与 Graph/Plot 入口。

## 进展

- 2026-10-12：统一目录、共享类型和三路实施分工已建立。Deno默认发布时间策略拒绝Dockview8.5.1，改选已发布稳定8.4.1；GridStack14官方Vue包可用。此前根用户变更保持。架构报告保存在临时目录，不作为工作状态文档。
- 2026-10-12：独立旧版服务的真实鼠标验证：横向缩放可752→376px；垂直拖350px高度880→882px失败。仅在临时浏览器响应固定rowHeight后436→772px通过，确认自适应行高随图表h反向变化抵消垂直缩放。Studio使用GridStack固定网格单位并将加入真实pointer回归。
- 2026-10-12：根级check-packages、check-models与CI check/test均通过；首次Studio Vite打包暴露VueFlow core1.42.1/minimap1.5.4缺isMacOs导出，已对齐现有Graph的core1.48.2。源码Deno配置改manual node_modules，运行打包配置auto仅用于干净staging，避免改写pnpm解析结果。后续仍需Studio浏览器/构建/二进制与toolkit/docs门禁。
- 2026-10-11：统一工作台真实浏览器已通过纵向resize、九宫格、Dockview分屏/刷新恢复和变量到精确模型端口跳转。多脚本独立输出已跑通；关闭后草稿未丢弃暴露同目录全部文件误归属，正在修正。版本与CI静态/9项测试通过。
- 2026-10-12：最终实现：一套Studio前后端，Dockview文档停靠、GridStack预设和真实缩放；多根发现、校验快照与单向精确追溯；独立脚本页和显式保存；工作区/旧快照导入/资源重新定位/Matplotlib全量导出。验收：55项Vue、33项Deno、1项Python导出、31项安装器、4项独立二进制与3条真实浏览器流程通过；toolkit/docs/版本/CI门禁通过，文档19项单测与20个教学示例通过。浏览器补充确认模型端口可读尺寸、保存视口精确恢复、GUI导出可点击及删除数据重新定位。
- 2026-10-12：交付追加：绘图页的数据源选择指令带文档身份，面板重新挂载不会被其它图页最后选中的数据源覆盖；新增隔离回归通过，前端总计56项。最终重新构建后的三个二进制哈希一致，真实浏览器3条与独立二进制4项再次通过。
2026-10-12：用户要求本轮提交 Studio 代码，但撤回根 README、CI 与正式文档中的入口迁移；已备份并撤回这些迁移。ROS2 不纳入本次提交。

## 历史进展

````

### `itemark-records/items/IM-161-Studio工作区.md`

````markdown
---
id: IM-161
kind: term
group: workspace
title: Studio工作区
aliases: Studio workspace
source: packages/fly_ruler/studio/src/types/studio.ts
---

## 定义

用户添加的资源引用、已打开文档及其布局共同构成的一次分析环境。

````

### `itemark-records/items/IM-164-Studio共享资源会话与隔离文档.md`

````markdown
---
id: IM-164
kind: fact
group: workspace
title: Studio共享资源会话与隔离文档
source: packages/fly_ruler/studio/server/app.ts; packages/fly_ruler/studio/src/stores/studioStore.ts
source_kind: 源码
verification: verified
---

## 事实陈述

Studio由一个Deno会话持有DuckDB、资源监听与事件连接，一个Pinia承载工作区；Dockview管理文档停靠，绘图页、模型图与脚本以文档身份隔离交互状态，绘图页内网格由GridStack管理。工作区保存资源引用、各文档状态与停靠布局，不内嵌原始数据。

````

### `itemark-records/items/IM-165-Studio记录到模型的精确单向追溯.md`

````markdown
---
id: IM-165
kind: fact
group: plot
title: Studio记录到模型的精确单向追溯
source: packages/fly_ruler/studio/server/model_artifact.ts
source_kind: 源码
verification: verified
---

## 事实陈述

仿真记录的artifact_key只在已登记产物中解析，并沿清单声明依赖得到已校验系统快照；模型视图与变量追溯复用该快照。只有系统身份、完整端口路径与分量可精确确认时才开放数据到模型的跳转，不反向查询曲线，也不通过向上猜目录或扫盘补全关联。

````

### `itemark-records/items/IM-169-整理Graph与实验Studio提交并完成全仓门禁.md`

````markdown
---
id: IM-169
kind: work
group: workspace
title: 整理Graph与实验Studio提交并完成全仓门禁
status: done
completion_note: 已补齐 Graph 功能文档、API 示例覆盖与 Itemark，根 pre-commit 和 Studio 独立 pre-commit 均完整通过；已提交非 ROS2 修改和实验 Studio，撤回 Studio 的共享入口迁移。
completion_evidence: '根 just pre-commit 退出码 0；packages/fly_ruler/studio/justfile pre-commit 全部通过；docs/guide/components/graph.md；docs/dev/components/graph.md；git 提交 feat(workspace): 完善Graph描述与布局并保存实验Studio，共 216 文件，ROS2 暂存项保留。'
---

## 目标

更新 Graph 描述、Markdown/KaTeX、折叠与自然布局文档和 Itemark，完成全仓 pre-commit，提交非 ROS2 改动并纳入实验性 Studio 代码；撤回 Studio 的根 README、CI 和正式文档迁移。

## 验收

Graph 功能与文档一致；实验性 Studio 保留源码和独立验证但不接管稳定入口；全仓门禁通过；提交排除 ROS2 gitlink、.gitmodules、ROS2 导航/文档/工作事项与相关 pyproject 修改。

## 当前下一步

本轮已完成；Studio 后续完善仍通过独立源码入口推进。

## 进展

2026-10-12：按用户最新要求备份并撤回 Studio 的共享入口迁移，保留 Graph 文档新增部分；Studio 自身 pre-commit 完整通过。根级门禁的静态与文档检查通过，Python 全量测试正在执行，已发现一项失败待定位。
- 2026-10-12：全仓 Python 回归 1199 项通过、4 项跳过；唯一失败为新 description 属性未登记示例目录，已补齐目录及可执行 DSL 示例，正在窄回归后重跑完整门禁。

- 2026-10-12：重新运行根 pre-commit：静态与文档检查、218 项 Rust、1200 项 core/std/发行回归、50 项教学示例、28 项 RL 和 53 项 Quad 测试通过；GTM 模型回归执行中。
- 2026-10-12：根 just pre-commit 完整通过：所有静态检查、Rust/core/std/示例/RL、四模型、Graph/Plot、31 项安装器、文档 19 项单测、图示、20 个教学脚本与 8 项 CI 测试均通过；Graph 浏览器 8 项通过。Studio 独立 pre-commit 此前完整通过。

## 历史进展

````

### `itemark-records/items/IM-170-Studio-IDE工作台与共享graph前端.md`

````markdown
---
id: IM-170
kind: work
group: workspace
title: Studio IDE工作台与共享graph前端
status: in_progress
completion_note: ''
completion_evidence: ''
---

## 目标

将 fly_ruler_studio 打磨为面向建模与仿真的 IDE 风格统一工作台（VS Code 气质，不是照搬 fr-graph 壳）；抽取共享 graph 前端供 fr-graph 与 Studio 共用，停止 modelgraph fork 漂移。与独立 fr-graph / fr-plot 并存，Studio 达到可用后再考虑退役二者。开发在分支 `feat/studio-ide-workbench`。

## 验收

- Studio 壳子无失效 token、字体与 chrome 统一走设计 token；activity bar / 侧栏 / 停靠区达到可用 IDE 质感
- graph 描述 Markdown + KaTeX、布局能力与独立 fr-graph 同源（共享模块），Studio 不再维护独立过时 fork
- 关键路径（多根资源、绘图文档、模型文档、脚本、精确追溯）无明显粗糙 bug
- 不改主线正式入口；不在未授权时推 main

## 当前下一步

等待艺术家对视觉 P0 的下一轮截图反馈；脚本 Logs 与 Plot 侧栏体验对齐；P2 间距 token / 动效统一暂缓。stores/api/IR 继续分叉。

## 进展

- 2026-10-12：modelgraph→graph-ui 续抽——`FlowCanvas` 迁入 `@graph-ui`（props / 回调 / `translate`；可选 `flowId` + `initialViewport` / `viewportChange`；内部统一 `NodesInitializedObserver`）；Studio/Graph 改为薄适配，多文档隔离测试保留。验证：见提交说明。分支 `feat/studio-ide-workbench`。
- 2026-10-12：modelgraph→graph-ui 续抽——`InspectorPanel` / `SystemOverviewPanel` 迁入 `@graph-ui`（props / 回调 / `translate`；窄视图类型 `ConnectionEntry`/`JacobianEntry`/`HighlightState` 等共享，不复制 IR schema）；Studio/Graph 改为薄适配；Studio 经 `highlightedPortPath` 保留 PortCard 追溯高亮；FlowCanvas 仍分叉（多文档 flowId/viewport）。验证：见提交说明。分支 `feat/studio-ide-workbench`。
- 2026-10-12：modelgraph→graph-ui 续抽——`PortCard`（`highlighted` prop）、`BreadcrumbNav`（items/回调/`translate`）、`NodesInitializedObserver` 迁入 `@graph-ui`；`BreadcrumbEntry` 类型共享；graph/studio 改为薄再导出或薄适配（Studio PortCard 接文档隔离 store 算追溯高亮）；Inspector/Overview 模板与 graph 对齐但仍分叉；FlowCanvas 本轮不抽。验证：见提交说明。分支 `feat/studio-ide-workbench`。
- 2026-10-12：modelgraph→graph-ui 续抽——路径工具（`leafName`/`relativePortRef`/`rankPathOptions`）、画布类型（含可选 `PortData.path`）与四类画布节点迁入 `@graph-ui`；graph/studio 改为薄再导出；`SubsystemNode` 经 `translate` prop 兼容 Studio `modelGraph.` 命名空间；README 列出剩余 fork。顺带加固新建曲线按色板去重取色（回归测试）。验证：studio `vue-tsc` 通过、vitest 57 passed；graph `vue-tsc` 通过。分支 `feat/studio-ide-workbench`。
- 2026-10-12：视觉 P0（艺术家复评 ab91188 后）——抽取 `StudioTitleBar`（Plot 中段不再重复 dock tab「Plot N」；模型面包屑 Teleport 到顶栏中段；Plot 上下文显隐「创建图表」）；检查器曲线默认只显示 displayName，resource id / hex 仅 tooltip；多曲线按索引语义 8 色循环；Chart 标题栏改为 ⋯ kebab（联动/全屏/删除）；变量列表主行短名 + `Root.ss::` 字幕，未关联改为 muted info；删除 `katex-review-demo.html`，`test_system.json` plant 增加长 $$ 公式并更新 artifact checksum。验证：studio `vue-tsc` 通过、vitest 56 passed；graph `vue-tsc` 通过。分支 `feat/studio-ide-workbench`。
- 2026-10-12：Phase 2 UI 抛光（Jack + 艺术家 P0/P1）——顶栏 `fly_ruler.svg` logo；activity bar 固定 48px + overflow-x hidden；壳层/中心/侧栏 overflow 纪律；Plot 短图例名（leaf + tooltip 全名）与浅网格；GridStack 手柄默认隐藏 hover 显；Dock tab icon/dirty/basename；资源库 Explorer 化 + 资源|变量可拖分栏（约 60/40）；KaTeX 块内横向滚动。验证：studio `vue-tsc` 通过、vitest 56 passed；graph `vue-tsc` 通过。分支 `feat/studio-ide-workbench`。
- 2026-10-12：Phase 1 落地——Studio IDE 壳（`--font-ui`、全面 `var(--border-color)`、activity bar Resources/Script/Logs/Inspector、圆角侧栏/停靠区、脚本检查器摘要）；新建 `packages/fly_ruler/graph-ui`（Markdown/KaTeX + IM-168 `autoLayout`），graph/studio 经 `@graph-ui` 接入；补充 `studio/AGENTS.md`。验证：studio `vue-tsc` 通过、vitest 56 passed；graph `vue-tsc` 通过。分支 `feat/studio-ide-workbench`。
- 2026-10-12：用户确认方向——共享 graph 模块；IDE 风格工作台；与 plot/graph 并存至 Studio 可用；分支开发。审计见仓库外 `/workspace/FlyRuler-studio-audit.md`。已开分支 `feat/studio-ide-workbench`。

## 历史进展

````

### `itemark-records/items/IM-171-Studio-UX统一与三方协作闭环.md`

````markdown
---
id: IM-171
kind: work
group: workspace
title: Studio UX统一与三方协作闭环
status: in_progress
completion_note: ''
completion_evidence: ''
---

## 目标

按 DESIGN_SYSTEM 将 Studio 交互与视觉全面统一：树、布局持久、检查器、Plot 工具条与新建入口、工作区选择器、Dialog/Toast/动效；bucy + 艺术家（交互）+ 架构师（代码）循环至完成。原则见仓库外 `/workspace/FlyRuler-studio-ux/DESIGN_SYSTEM.md`。

## 验收

- ROADMAP 切片 S0–S5 与 A1 均 done 或 Jack 书面延期
- 无 `window.confirm`；Dialog/Toast 单一路径；Toast 右下
- 布局折叠/拖拽/持久一致；树与检查器达 IDE 可用
- 新建图表在 Plot 语境；有新建脚本入口
- 壳原语在 `@ui`，画布领域在 `@graph-ui`
- 三方 P0 / must-fix 清零

## 当前下一步

S0 实现与双审；并行维护组件清单。

## 进展

- 2026-10-12：Jack 确认全面 UX 统一与三方协作；草案 DESIGN_SYSTEM + ROADMAP + skill Design-arch triad loop；已叫醒艺术家与架构师。
- 2026-10-12：2026-10-13：@ui 密度扩面落地 feat/studio-ide-workbench（基线 a74b04f；tip 4197bae）。tokens 控制阶 + PanelSection/Button/Empty/MetaCard；D-1…D-6 自检见 UI_DENSITY_EXPAND_HANDOFF.md；shots density-shots/。Tree P1 未重做。A1 defer。
- 2026-10-12：@ui 密度 §8 落地 feat/studio-ide-workbench（基线 781f661；tip 1da7419）。AppTopBar/Dialog/Prompt/Toast/Select(ui.css)/Combobox；S8-1…S8-6 自检见 UI_DENSITY_S8_HANDOFF.md；shots s8-shots/。交互契约未改。A1 defer。
- 2026-10-13：@ui 密度 §9 落地 feat/studio-ide-workbench（基线 e2d76be；tip 1d304db）。ResizeHandle 视觉/命中 + DockTabChrome/token/dockview-bridge；StudioDockTab 变薄；S9-1…S9-6 自检见 UI_DENSITY_S9_HANDOFF.md；shots s9-shots/。Toast P1 已在基线跳过。交互契约与 Jack-P0 dock 会话未改。A1 / Plot 工具条 defer。

## 历史进展

````

### `itemark-records/items/IM-172-S0-Dialog-Toast与壳布局持久化.md`

````markdown
---
id: IM-172
kind: work
group: workspace
title: S0 Dialog Toast与壳布局持久化
status: in_progress
completion_note: ''
completion_evidence: ''
---

## 目标

统一 Studio 对话框与 Toast（右下、可动画），消灭 `window.confirm`；左右栏宽度/开合与左栏分段折叠可持久；可拖区域行为一致；落地动效 token。壳级原语放 `@ui`。

## 验收

- 所有确认/删除/取消走 `BaseDialog`；无 `window.confirm`
- Toast 默认右下，入退场统一，可关闭
- 左/右栏宽度与开合、左栏各段折叠跨会话保留；文档切换不丢 app 级壳布局
- 可拖/不可拖规则文档化且实现一致
- 动效 duration/easing token；`prefers-reduced-motion` 降级
- 艺术家交互 P0 关闭；架构师 must-fix 关闭

## 当前下一步

艺术家交互审 + 架构师代码审；修 P0 后勾选完成。

## 进展

- 2026-10-12：艺术家确认原则并收紧 Toast/confirm/三段名/就近新建；DESIGN_SYSTEM→v0.1。
- 2026-10-12：S0 实现落地——`window.confirm` 清零；`requestConfirm` 异步排队；Toast 右下+状态栏预留+≤3 队列+同 id 去重；motion token；左栏三段折叠+开合/宽度/ratio 持久；创建图表迁入 Plot 工具条。待艺术家交互审 / 架构师代码审。
- 2026-10-12：架构师预审通过——@ui/graph-ui 边界、App vs document persist、异步 Dialog/单槽、S0 checklist；已注入实现中。

## 历史进展

````

### `itemark-records/items/IM-173-S1-资源树与工作区选择器.md`

````markdown
---
id: IM-173
kind: work
group: workspace
title: S1 资源树与工作区选择器
status: in_progress
completion_note: ''
completion_evidence: ''
---

## 目标

深入优化左侧资源树与内容容器；统一 Tree 交互（展开/选中/空态/滚动）；重做工作区文件选择面板的展开体验；relocate 改 Dialog 表单。

## 验收

- 树缩进、悬停、选中、箭头、空态一致；无双滚动怪容器
- 工作区选择展开流畅、可预期、可取消（backdrop + Esc + 焦点归还）
- Tree Shell 原语在 `@ui`；领域数据留 studio
- relocate 禁 window.prompt；走 requestPrompt 异步队列
- 艺术家交互 P0 关闭；架构师无 must-fix

## 当前下一步

艺术家 P0 复验中；通过后 IM-175 S2。

## 进展

- 2026-10-12：S0 收口后开工。
- 2026-10-12：S1 实现落地——`@ui` TreeShell/TreeRow/BasePromptDialog；PanelSection `--motion-panel` 折叠动效；工作区选择器 overlay（z-120、backdrop、Esc、焦点归还）与资源树共用 `StudioDirectoryList` chrome；relocate → `requestPrompt`/`BasePromptDialog`；remove-root 描述可插值 label；vitest 15 files / 66 tests；`rg window.prompt|window.confirm` 为零。详见 `/workspace/FlyRuler-studio-ux/S1_HANDOFF.md`。
- 2026-10-12：S1 落地 3e0c7f1——TreeShell/TreeRow、workspace picker modal、BasePromptDialog relocate、PanelSection 动效；vitest 66；已交双审。
- 2026-10-12：架构师 S1 must-fix PASS，架构门关闭。

- 2026-10-12：艺术家 P0 跟进——`@ui` `useFocusTrap` 抽出并接线 BaseDialog/BasePromptDialog/workspace picker；PanelSection 折叠 `inert` + flex 不占空洞；资源根 TreeRow `passive`；vitest 66；交艺术家复验。详见 S1_HANDOFF Artist re-verify。

## 历史进展

````

### `itemark-records/items/IM-174-S3-Plot工具条与新建入口.md`

````markdown
---
id: IM-174
kind: work
group: plot
title: S3 Plot工具条与新建入口
status: in_progress
completion_note: ''
completion_evidence: ''
---

## 目标

「创建图表」从全局顶栏迁回 Plot 文档工具条；补「新建脚本」入口；理顺 Plot 顶区图标布局与交互。

## 验收

- 新建图表仅在 Plot 语境就近出现
- 新建脚本与新建 Plot 同级可见（资源树或脚本区）
- Plot 工具条左主操作 / 右次要，无飘中图标带
- 艺术家交互 P0 关闭

## 当前下一步

实现已交审：等待艺术家交互审 + 架构师代码审（见 `/workspace/FlyRuler-studio-ux/S3_HANDOFF.md`）。

## 进展

- 2026-10-12：S3 实现于 `feat/studio-ide-workbench`。创建图表仅 `WorkspaceToolbar`（`plot-create-chart`）；布局预设从 ChartCanvas 并入同工具条左区；导出右区。资源库 + Script 活动「新建脚本」→ `studio.createScript` + `POST /api/script/create`。`tsconfig.app.json` 补 `@vue-flow/background|minimap`。vitest 69 / vue-tsc 清洁。handoff：`S3_HANDOFF.md`。

## 历史进展

````

### `itemark-records/items/IM-175-S2-检查器样式与结构统一.md`

````markdown
---
id: IM-175
kind: work
group: workspace
title: S2 检查器样式与结构统一
status: in_progress
completion_note: ''
completion_evidence: ''
---

## 目标

统一 Plot/Model/Script 检查器样式与结构：分段、密度、空态、与右栏 chrome 一致。

## 验收

- 检查器视觉与交互对齐设计系统（`@ui` PanelSection + inspector-* + BaseEmptyState）
- Plot/Model/Script 同一 section chrome / density
- 艺术家交互 P0 关闭；架构师壳边界 P0 关闭

## 当前下一步

实现已落地 · 待艺术家交互审 + 架构师代码审（见 `/workspace/FlyRuler-studio-ux/S2_HANDOFF.md`）。

## 进展

- 2026-10-12：共享 inspector chrome 写入 `@ui/ui.css`；Script 迁 PanelSection；graph-ui InspectorPanel 改用 PanelSection/BaseEmptyState（无 Pinia）；Plot 对齐 inspector-body 单滚动；CurveEditor 字段 class 对齐；vitest 66 pass。

## 历史进展

````

### `itemark-records/items/IM-176-S4-Model文档壳与左栏段对齐.md`

````markdown
---
id: IM-176
kind: work
group: workspace
title: S4 Model文档壳与左栏段对齐
status: in_progress
completion_note: ''
completion_evidence: ''
---

## 目标

Model 文档壳（overview + canvas chrome）与左栏 Resources / S2 inspector 同方言：可拖拽概览宽并壳级持久化；PanelSection comfortable；空/错态 BaseEmptyState；单滚动。

## 验收

- Overview 宽度可拖；resize-end 写入 `fr-studio-model-overview-width`（非文档 IR）
- Overview 段折叠仍走 `fr-graph-collapsed-sections`（不进 `fr-studio-collapsed-sections`）
- PanelSection density=`comfortable`，与左栏 / S2 同 fold/inert 契约
- 空/错态 `@ui` BaseEmptyState（错误保留 role=alert）
- 单滚动：壳 overflow hidden，仅 overview `inspector-body` 滚
- 艺术家 / 架构师 P0 关闭

## 当前下一步

实现已落地 · 待艺术家交互审 + 架构师代码审（见 `/workspace/FlyRuler-studio-ux/S4_HANDOFF.md`）。

## 进展

- 2026-10-12：S4 实现于 `feat/studio-ide-workbench`。`createUiChromeStore` 增 `modelOverviewWidth`；`StudioModelDocument` PanelResizeHandle + BaseEmptyState 错态；graph-ui `SystemOverviewPanel` comfortable 段 + BaseButton 工具条 + 单滚动 overview-panel。vitest 71 / vue-tsc 清洁。handoff：`S4_HANDOFF.md`。

## 历史进展

````

### `itemark-records/items/IM-177-Jack-P0-布局Dialog左栏脚本tab.md`

````markdown
---
id: IM-177
kind: work
group: workspace
title: Jack-P0 布局保曲线·Dialog z·左栏IA·脚本tab
status: in_progress
completion_note: ''
completion_evidence: ''
---

## 目标

关 Jack 点名的四条交互阻断（布局丢曲线 / Dialog 蒙层漏盖 / 左栏四区混乱 / 脚本 tab 倾泻），**不开 S5**。对照 `/workspace/FlyRuler-studio-ux/JACK_UX_P0.md` + `JACK_P0_ARCH.md`。

## 验收

- A-1 当前 Plot 套布局预设：同 documentId、曲线 key 保留；预设不走 createPlot
- A-2 `@ui` Dialog/Prompt 蒙层盖住顶栏/工具条/菜单；Toast 可高于 Dialog
- A-3 资源库 browse 为模态 picker；树有 selected；Resources 三段 IA
- A-4 script list 收窄为 entry+同目录/import graph；Dock 仅 session documents
- A-5 无 window.confirm 回归；不开 S5
- 艺术家 / 架构师复验关双门

## 当前下一步

实现已落地 · 待艺术家交互审 + 架构师代码审（见 JACK_UX_P0.md）。

## 进展

- 2026-10-12：Jack-P0 实现于 `feat/studio-ide-workbench` tip `5a6bcf0`（基线 S4 `8947d8e`；commits `6ab67ea`/`9cc0c0d`/`9e10207`/`5a6bcf0`）。vitest 74 / vue-tsc 清洁 / deno script_files 5 passed。详见 JACK_UX_P0.md implement notes。S5 未开。

## 历史进展

````

### `itemark-records/items/IM-178-S5-曲线稳定配色-空载错态-焦点.md`

````markdown
---
id: IM-178
kind: work
group: workspace
title: S5 曲线稳定配色·空载错态·焦点
status: in_progress
completion_note: ''
completion_evidence: ''
---

## 目标

Studio Phase 3 **S5**：曲线稳定配色（document IR）/ Model loading≠empty≠error / 空态统一 BaseEmptyState / 焦点契约不新开 manager。对照 `/workspace/FlyRuler-studio-ux/S5_UX.md`。

## 验收

- A-1 同 curveKey 着色后关 Plot 再开 / 删再加 → 同色
- A-2 `curveStyles[].color` 随 document 持久，不在 `fr-studio-*` chrome
- A-3 Model：载态可辨；失败 alert；真无系统才「无系统」
- A-4 本片空/载/错只经 BaseEmptyState；无第二套 empty 组件
- A-5 Tab/Esc：Dialog Esc 回触发；不新开 focus manager
- A-6 无 window.confirm；未开 A1 整包迁原语

## 当前下一步

实现已落地 · 待艺术家交互审 + 架构师代码审（见 S5_HANDOFF.md）。

## 进展

- 2026-10-12：S5 实现于 `feat/studio-ide-workbench`（基线 Jack-P0 `d20c1d3`；tip `9f68f14`）。hash-prefer 配色 + Model loading 门闩 + logs BaseEmptyState + Script 活动不自动开脚本。vitest 84 / vue-tsc 清洁。A1 未开。

## 历史进展


````
