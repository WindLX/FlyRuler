---
id: IM-74
kind: work
group: graph
title: 美化fly-ruler-graph的密度、折叠、连接检视、布局与导航
status: done
completion_note: 按用户四轮反馈完成：密度基准收到 11px、左栏五栏目独立折叠并持久化、连接与 Jacobian 专属栏目及检视、布局高度模型重写与受控重排、store 驱动画布与侧栏双向高亮（新增 nodeHighlight.ts 三级高亮）、顶栏收到 44px 并新增 BaseButton xs 与自绘画布工具条、新增 BaseCombobox 与面包屑分层补全跳转、抽取并复用 PortCard 统一端口展示。用户已审阅通过。
completion_evidence: graph 下 just check EXIT 0；just test 33 passed / 0 failed（含新增 tests/frontend/node_highlight_test.ts 5 例）；pnpm build 成功；提交 a0a6dfc（15 文件，+571/−195）；截图 build/IM-74-evidence/（仓库根，14 张，含 graph_before_*、graph_after_*、graph_round2_*）。
---

## 目标

按用户要求（m14602）美化 FlyRuler Graph 前端：基础字号与密度向 fr-plot 对齐但**不抄配色**，左侧栏各栏目可折叠，为连接提供专属栏目与检视，修复流程图节点互相遮盖，实现左右栏与画布的选中/悬停双向高亮，面包屑支持手动输入跳转与自动补全。

## 范围

- 密度与字号：在 `packages/fly_ruler/graph/src/style.css` 建立字号/行高 token，把基准降到 plot 的 11px 档（对齐 `packages/fly_ruler/plot/src/style.css:70-76` 的 11px、`.app-toolbar` 34px、按钮 11px/24px），并让 `AppTopBar.vue`、`base/BaseButton.vue`、`panels/SystemOverviewPanel.vue`、`panels/InspectorPanel.vue`、`panels/BreadcrumbNav.vue` 收敛到 token；不改动配色 token。
- 侧栏折叠：模块、暴露输入、暴露输出、子系统、连接五个栏目独立折叠，状态存 `src/stores/uiStore.ts` 并持久化到 localStorage，另提供"全展开/全收起"。
- 连接栏目：新增 `systemStore.connectionEntries`（连接下标 → 边 id `e_<i>` → 相对标签），左栏逐条列出 `源 → 目标` 并挂「输入到输出」专属 tag；选中连接时左栏展开专属 inspect 展示两端与属性；画布边点击与侧栏条目双向联动。Jacobian 虚拟边 `jac_<n>` 不进栏目（Q9 按推荐执行），画布上仍可点。
- 布局：修正 `src/composables/useAutoLayout.ts` 的高度模型（block/subsystem 真实高 ≈ 69+22N、补 subsystem 统计行、expression 行高、`ExposedPortNode` 定宽），并在 `nodesInitialized` 后用 Vue Flow 已测尺寸做一次受控校正重排。
- 双向高亮：`systemStore` 增加 `selectedEdgeId`/`hoveredNodeId`/`hoveredEdgeId`，节点与边选中互斥、hover 为临时态；画布节点/边改由 store 派生高亮（不再依赖 Vue Flow 内部 selected），必要时才 `fitView`。
- 面包屑：新增 `src/components/base/BaseCombobox.vue`，`panels/BreadcrumbNav.vue` 支持手动输入 + 分层自动补全（当前层兄弟条目 + 前缀/子串/首字母匹配）、↑↓/Enter/Esc、非法输入标红；跳转 = 逐级下钻 + 选中 + 居中，新增 `systemStore.jumpToPath` 与全树路径清单。
- 测试：新增/扩展 Deno test（连接条目、选中与 hover、折叠持久化、路径补全、20 端口夹具的布局不重叠断言），并跑 graph `just check`/`just test` 以及仓库相应门禁。

## 验收

- 默认视图密度与 plot 一致（11px 基准、紧凑 topbar 与侧栏），配色仍为 graph 自身主题。
- 五个栏目可独立折叠且刷新后保持；"全展开/全收起"可用。
- 连接栏目显示 `源 → 目标` 与专属 tag；点击连接行或点击画布边进入同一选中态，左栏专属 inspect 显示两端与属性；点空白清除。
- 20 端口级别的长节点在流程图里不再互相遮盖，节点间距可见。
- 侧栏/面包屑选中能在画布高亮对应节点或边，画布选中也能点亮侧栏条目；hover 为临时高亮。
- 面包屑输入可补全并跳转到任意已存在的子系统路径，非法输入给出提示且不跳转。
- `cd packages/fly_ruler/graph && just check && just test` 全绿，且附上默认/折叠/选中连接/长节点/面包屑跳转的前后对比截图。

## 当前下一步

- 等用户审阅二轮/三轮反馈的实机效果（顶栏高度、自绘工具条、统一高亮、连接检视端口卡片）。

## 进展

- 用户已确认 Q1–Q8：只改 graph、按名对齐 plot 数值不抽共享包、配色不抄；Q9 按推荐执行（连接栏目只列真实连接）。
- 2026-10-03 实现完成：密度基准 11px（`src/style.css` 的 body/按钮/topbar token）、左栏五栏目独立折叠并持久化到 localStorage（含全展开/全收起）、连接栏目分「输入到输出」/「Jacobian 依赖」两组、右栏新增连接与 Jacobian 检视、`useAutoLayout.ts` 高度模型重写为真实行高并在 `nodesInitialized` 后做一次测量校正、store 驱动画布与侧栏双向高亮、新增 `BaseCombobox.vue` 与面包屑分层补全/跳转。
- 2026-10-03 门禁：`cd packages/fly_ruler/graph && just check` EXIT 0（prettier / eslint 仅 BaseCombobox 三条 require-default-prop warning / vue-tsc / deno fmt / deno lint / deno check）；`just test` EXIT 0，28 passed / 0 failed。
- 2026-10-03 真机截图（gitignored `build/IM-74-evidence/`，同一 1600x1000 视口、同一 schema-3 产物）：改造前 `Sys/07fca54f`（quat_body 与 matrix_body 各 13 端口）重叠 1 处、161x74 px；改造后同产物重叠 0 处、两节点间距 62 px。稠密产物 `Root/379fd0ea`（13 模块 / 59 连接 / 24 端口）改造后 38 个节点重叠 0 处。另附 选中连接（左栏行 + 画布边 + 右栏属性联动）、面包屑候选（Root/ground）、子系统检视、折叠栏目 截图。
2026-10-04 按用户二轮反馈（m15354）统一高亮层级：新增 src/utils/nodeHighlight.ts 与 --accent-ring/--accent-halo/--accent-muted token，四类节点与边共用同一套主/关联高亮类串；ExposedPortNode 的方向配色与高亮改为互斥，修掉「输入输出节点高亮太浅」（真因是两条 border-color 工具类互相竞争）。实机计算样式：选中 border rgb(22,102,197) + ring rgba(22,102,197,.45) 2px，关联 border rgba(22,102,197,.62) + ring rgba(22,102,197,.2) 2px，关联边 stroke 同色 2px、常态边 1px 灰。
2026-10-04 顶栏收小到 44px（原约 64px）：min-h-14→min-h-9，铭牌去掉 40px logo 卡片与副标题、logo 24px，四个按钮改用新增的 BaseButton xs 尺寸；画布工具条自绘（去掉 @vue-flow/controls，改 lucide 图标 + .canvas-control 24px，新增适配画布与锁定节点位置并补 i18n）。
2026-10-04 按用户三轮反馈（m15461）复用端口卡片：新增 src/components/base/PortCard.vue，块/子系统端口列表与连接/Jacobian 的源目标端点共用同一张卡片；systemStore 新增 resolvePortData/endpointPortData，连接检视现在能显示解析出的 dtype/dim/unit/manifold 与描述（实机：源 force system::force Float [3] Euclidean / 目标 force_body quat_body::force_body Float [3] N Euclidean Force in body frame）。
2026-10-04 门禁与提交：新增 tests/frontend/node_highlight_test.ts（5 例）；packages/fly_ruler/graph 下 just check EXIT=0、just test 33 passed / 0 failed、pnpm build 成功；实机截图见 build/IM-74-evidence/graph_round2_*.png；提交 a0a6dfc（15 文件，+571/−195）。
2026-10-03 用户审阅通过并确认 Q1–Q8（只改 graph、按名对齐数值不抽共享包、不抄配色）；本条置为 done，共享 UI 层与 plot 侧对齐作为后续工作项另行记录。
