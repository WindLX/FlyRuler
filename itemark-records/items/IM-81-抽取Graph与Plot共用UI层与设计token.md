---
id: IM-81
kind: work
group: viz
title: 抽取Graph与Plot共用UI层与设计token
status: done
parent: IM-54
completion_note: Graph 与 Plot 已共用 packages/fly_ruler/ui：设计 token 与通用样式集中到 tokens.css 与 ui.css，十个共享组件（含 MetaCard 五段式卡片壳与 useUiChrome store 工厂）落盘，两端经 vite alias、tsconfig paths 与 deno import map 接入，plot 删除同名自绘基础组件，graph 的 AppTopBar/PortCard/PanelSection 退化为包装器且 uiStore/nodeHighlight/payload 改为再导出。
completion_evidence: graph：just check EXIT 0（eslint 0 error，9 条 vue/require-default-prop 警告全部位于 ui/src）；just test ok | 39 passed | 0 failed；pnpm build 成功。plot：just check EXIT 0；just test 全绿（vitest 32 passed、deno 44 passed、python 1 test OK）；just build 产出 bin/fr-plot 73.62MB；just test-binary Ran 1 test OK。两端构建产物含仅 ui/src 使用的 z-60 与 max-h-36 类，确认 Tailwind @source 覆盖共享层；localStorage 键 fr-graph-* 与 fr-plot-* 迁移后不变。提交 82ebc1d。
---

## 目标

新建 packages/fly_ruler/ui 作为 Graph 与 Plot 共用的唯一 UI 事实源（按 Q10(a)/Q11(b)/Q12）：
- tokens.css：从 graph style.css 抽出的 :root 与 [data-theme=dark] 全部 token，此后唯一 token 源。
- ui.css：body 基线 11px/1.45、.wrap-anywhere、.toolbar-group、.toolbar-inline-label、.toolbar-select、.base-select*、.canvas-control、.panel-resizing、滚动条、窄屏与 reduced-motion。
- 组件：BaseButton、BaseSelect、BaseCombobox、BaseToastRegion、BaseDialog、BaseEmptyState、PanelResizeHandle、PanelSection、MetaCard（PortCard 五段式壳）、AppTopBar。
- utils/highlight.ts（三级高亮）与 composables/useUiChrome.ts（store 工厂：主题、左右栏开关与宽度、折叠分区、toast、dialog）。
- 两端用 vite alias @ui 与 tsconfig paths 消费，resolve.dedupe 含 vue/vue-i18n/pinia，Tailwind @source 指向 ../../ui/src，dev 放开 server.fs.allow。
- 硬规则：共享组件不调用 t()、不 import app 内 @/；两端 localStorage 前缀保持 fr-graph-*/fr-plot-* 不变；kit 只被 Vite 打进 dist/，deno compile 不受影响。

## 验收

- 两端 just check / just test / just build 全绿，graph 现有前端测试保持通过。
- plot 删除自绘的同名基础组件并从 @ui 引入；graph 的 PortCard 改为 MetaCard 包装。
- 两端顶栏、面板边框、按钮、下拉、Toast/Dialog、空状态与基准字号配色一致。
- graph 与 plot 的 localStorage 键不因迁移失效，主题与面板宽度设置保留。

## 当前下一步

创建 ui 包骨架与 tokens.css/ui.css，先接 graph（保持前端测试全绿），再接 plot。

## 进展

2026-10-03 立项：用户已确认 Q10(a) 独立 ui 包物理形态、Q11(b) 按当前 graph 状态抽取、Q12 kit 清单与硬规则；主体实施待开始。
2026-10-03 开始实施：创建 ui 包骨架并先接 graph。
W1 骨架完成：packages/fly_ruler/ui/ 的 token、通用样式与 10 个共享组件全部落盘，Graph 与 Plot 均已接入（vite alias @ui + 裸依赖 alias + dedupe + fs.allow、tsconfig paths/include、style.css 相对 @import 与 @source、deno.jsonc 的 @ui/vue/pinia 映射、package.json 的 format/lint 覆盖 ../ui/src）。证据：graph 与 plot 的 just check / just build 均 EXIT 0，graph just test = 34 passed / 0 failed；graph dist CSS 含仅共享层使用的 z-60、max-h-36 类，证明 Tailwind @source 扫描到 ui/src（2026-10-03）。
2026-10-03 完成：见完成说明与证据；静态检查由两端 prettier/eslint 一并覆盖 ui/src（需 --config 指定各应用配置），ui/eslint.config.js 转发 graph 配置。

## 历史进展
