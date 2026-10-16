---
id: IM-167
kind: work
group: graph
title: 统一Graph描述Markdown与KaTeX渲染并验证长内容
status: done
completion_note: Block、System 与 Port 使用统一 Markdown/KaTeX 组件；原生 HTML 转义、链接协议限制、长内容局部滚动，默认 144px 折叠并支持手动展开。
completion_evidence: packages/fly_ruler/graph/src/components/base/MarkdownDescription.vue；packages/fly_ruler/graph/src/utils/description.ts；Graph pre-commit：50 项 Deno 与 8 项浏览器回归通过；docs/guide/components/graph.md；docs/dev/components/graph.md
---

## 目标

在独立 Graph 中以同一组件渲染 Block、根/嵌套 System、Port 的 Markdown 描述，并使用 KaTeX 渲染数学；不修改 Studio。

## 验收

支持基础 Markdown、表格、行内及块级数学；原生 HTML 按文本显示、链接校验、非法公式可读；长段落、长链接、长公式和代码块在窄侧栏及深浅主题中可用；单元和真实浏览器回归通过。
统一组件默认预览高度 144px，长描述可展开/收起，短描述无按钮，选中对象与侧栏宽度变化后状态正确。

## 当前下一步

功能、回归和文档已完成，随工作区门禁统一提交。

## 进展

- 2026-10-12：Markdown/KaTeX 解析与统一组件已接入全部描述展示位置，深浅主题、窄侧栏、复杂长描述和错误公式的浏览器回归通过。视觉检查后改进宽表格的最小列宽与局部横向滚动，正在执行最终门禁。
- 2026-10-12：用户追加要求：统一描述默认最多显示 144px 高度，长说明可手动展开/收起，短说明不显示按钮；正在补充实际溢出检测、双语文案和浏览器回归。

## 历史进展
