---
id: IM-96
kind: work
group: docs
title: 拆分 std 运行时开发文档并说明 Parquet 布局
status: done
completion_note: std 运行时开发文档已拆为环境、循环、记录三章，补齐 Parquet/JSON 结构与保存回读边界，用户手册和导航已互链。
completion_evidence: docs/dev/components/std/06-runtime-env.md；docs/dev/components/std/07-runtime-loop.md；docs/dev/components/std/08-runtime-record.md；just check-docs 通过（含 API 漂移）；文档单测 19 项和示例 18 个通过；test-docs 首次在未修改 Mermaid 页面渲染超时，单独复跑 _diagrams 18 页全部通过；git diff --check 通过。
---

## 目标

拆分 std 环境、循环、记录的开发文档，依据源码详细说明 Parquet 与 JSON 布局，并从用户手册引用。

## 验收

新页登记导航并互链；格式、链接、构建与文档回归通过；文件格式与 Recorder/Loader 实现一致。

## 当前下一步

已完成，可审阅文档。

## 进展

已拆分环境、循环与记录三章，完成 Parquet/JSON 格式说明、导航和用户手册互链，修正布局简写与异步保存语义；链接与正文检查通过，完整门禁运行中。
完成验证：check-docs 通过；19 项文档单测、18 个教学示例、API 漂移通过。首次完整测试在 std 架构页 Mermaid 渲染超时，单独复跑图示检查 18 页全部通过。未提交或推送。

## 历史进展
