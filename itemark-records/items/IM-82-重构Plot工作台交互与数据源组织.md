---
id: IM-82
kind: work
group: plot
title: 重构Plot工作台交互与数据源组织
status: done
parent: IM-54
depends_on:
- IM-81
completion_note: Plot 工作台改为先建图表并自动选中、左栏挑选数据源、点变量即加入的流程：数据源改为按目录分组的卡片，卡头展示文件名、相对路径、列数、时间跨度、后端与执行顺序，卡内变量树由 metadata.columns 客户端推导，卡片与批次展开状态本地记忆；图表卡有三态选中、图标组与全屏；右栏拆成图表、曲线、脚本、导出四个分区，曲线可展开端口详情；脚本区展示超时、退出码与截断输出；具名模板可保存、列出、套用与删除且只存视图。
completion_evidence: plot just check EXIT 0；just test 全绿（vitest 32 passed，含新增的 chartStore 多选与 addCurvesToSelected、variableTree 保序、artifactStore 三态与缓存、uiStore 分区折叠、WorkspaceLayout 引导加入与搜索用例；deno 44 passed；python Ran 1 test OK）；just build 产出 bin/fr-plot 73.62MB；just test-binary Ran 1 test OK。提交 8c1e14b。
---

## 目标

重构 plot 工作台（按 Q1-Q9、Q13-Q16）：
- 交互模型改为 新建图表 → 图表被选中（多选）→ 左栏挑数据源 → 点击即加入被选中图表；未选中图表时给明确引导而非静默失败。
- 数据源卡片化：顶部搜索（文件名/相对路径/场景/变量名）、按目录分组、组级整组加入；卡头显示文件名、场景相对路径、列数、时间跨度与 compiled_model 的 backend/execution_order 标签；卡内变量树由 metadata.columns 客户端推导（零请求），批次与时间跨度首次展开懒加载一次并缓存；折叠状态记忆；不做虚拟滚动。
- 图表卡：卡头右对齐图标组（同步/检视/全屏/删除），悬停/选中/编辑三态，选中用共享三级高亮的 primary；加入曲线后受影响卡片约 800ms 脉冲；全屏铺满工作区、两侧栏收起、Esc 退出。
- 右栏分区化（图表 / 曲线样式 / 脚本 / 导出），脚本与导出收进 PanelSection；每条曲线可选左右轴，双轴范围放轴小节；脚本补默认 60s 超时与 stdout/stderr 展示。
- 视图模板：服务端具名落盘且只存视图不绑数据源，缺失项走 missing: warn|strict。
- 服务端配套：新增 plot/server/schema.ts、模板路由、cli 新增 --artifact、shebang 补 --allow-env、zod 校验失败由 500 改为 400。
- 类型修正：FileMetadata/CompiledModelMeta 去掉 source_code_snippet 并补 artifact_key，删除 VariableNode.name 死字段。
- i18n：新增文案同步 zh-CN 与 en-US。

## 验收

- 新建图表后立即处于选中态，左栏点变量即加入；未选中时有可见引导。
- 数据源卡片显示卡头元数据与客户端推导的变量树，展开一次后再次展开不重复请求。
- 多条曲线加入后 Toast 汇总（已加入 N 条到 M 张图表）且受影响卡片脉冲。
- 右栏四个分区可折叠并持久化，脚本运行有超时错误与输出展示。
- 模板可保存、列出、载入、删除，只含视图。
- plot just check / just test / just build / just test-binary 全绿，新增用例覆盖多选、加入报告、折叠记忆与 400 语义。

## 当前下一步

先改 chartStore 多选与 addCurvesToSelected，再做 SourceCard/VariableTree 与 ChartCard/ChartCanvas，随后右栏分区与模板，最后服务端配套。

## 进展

2026-10-03 立项：用户已确认 Q1-Q9、Q13(a)、Q14(b+a)、Q15、Q16 与 Q18；依赖 IM-81 的共享 UI 层。
2026-10-03 完成：见完成说明与证据；服务端错误契约由 500 调整为 4xx 加 detail，并在 app_test.ts 增加 400 断言。
2026-10-03 收尾补强（bc8e795）：数据目录不存在时服务不再崩溃，改为打印提示并每 2 秒轮询等待目录出现，目录出现后建立监听并广播整目录重扫（plot/server/watch.ts 新增 WATCH_RETRY_MS 与延迟启动分支，cli.ts 增加目录检查提示，新增 tests/server/watch_test.ts）；实测 just dev-server serve 在缺失目录下可正常启动与优雅退出。

## 历史进展
