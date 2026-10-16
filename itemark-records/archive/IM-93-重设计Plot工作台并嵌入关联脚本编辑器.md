---
id: IM-93
kind: work
group: plot
title: 重设计Plot工作台并嵌入关联脚本编辑器
status: done
completion_note: 完成已确认的三栏工作台、Monaco 多文件编辑与脚本监听/冲突管理，修复审查发现和用户反馈的界面细节，并同步教程与 API。
completion_evidence: Plot check/test/build/test-binary 通过：39 前端、49 Deno、1 Python 导出、2 二进制回归；根 toolkit/docs 检查与回归通过。GTM 250/250/230 列真实数据浏览、网页保存、最大化/还原、分隔条、双轴、夜间 tooltip、411 字符导出通知均已核验。实现与回归位于 packages/fly_ruler/plot、共享 ui 与 docs。
parent: IM-54
---

## 目标

实施已确认的Graph风格三栏工作台、活动栏、紧凑数据目录与Monaco关联脚本编辑器；修复本轮Standards和Spec发现的问题。

## 验收

GTM数据浏览、脚本多文件保存与冲突、监听手动重跑、双轴渲染及Python导出一致；前端、Deno、二进制与toolkit/docs相关检查通过。

## 当前下一步

实施完成；提交及正式发布由 IM-94 跟踪。

## 进展

已落实工作台、Monaco多文件编辑与修订冲突、脚本监听手动执行、双轴渲染/Python导出；原审查问题已修复，复核补修脚本刷新与保存竞态、模块删除草稿及source晚到请求。用户实时反馈继续修正界面密度、卡片、中文提示、共享分隔条及曲线表单，尚未最终收尾。
修复 Python 导出通知长路径溢出：通知内容允许收缩并按需断行，保留完整路径。浏览器实测 411 字符路径无水平溢出；Plot check/test/build/test-binary 及根 check-toolkit 通过。

## 历史进展
