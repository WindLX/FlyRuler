---
id: IM-98
kind: work
group: workspace
title: 补齐共享 Vue 组件可选属性默认值
status: done
completion_note: 三个共享 Vue 组件的 11 个可选属性已显式声明 undefined 默认值，保留原有缺省行为。
completion_evidence: packages/fly_ruler/ui/src/components/BaseCombobox.vue、MetaCard.vue、PanelSection.vue；Graph 与 Plot just check 均通过，ESLint 无告警，vue-tsc、Prettier 和 Deno 检查通过；git diff --check 通过。
---

## 目标

消除 BaseCombobox、MetaCard、PanelSection 共有 11 项 vue/require-default-prop 告警，保持未传入属性时的行为。

## 验收

Graph/Plot lint 无这些告警，格式与 Vue 类型检查通过。

## 当前下一步

已完成，无待办。

## 进展

在 withDefaults 中为未声明默认值的可选属性显式设置 undefined；保持 DOM 属性省略、默认值块隐藏、计数隐藏及现有派生逻辑。
Graph、Plot 的 just check 全部通过，原 11 项告警消失。仅改默认值声明，未改变交互逻辑，未新增测试或运行全量回归；未提交或推送。

## 历史进展
