---
id: IM-97
kind: work
group: docs
title: 深化 core 与 std 开发者手册的源码剖析
status: done
completion_note: core/std 开发者手册已扩展为源码阅读专题，补齐调用链、不变量、扩展影响与验证入口，导航及用户手册引用已整合，双轴审阅问题已修复。
completion_evidence: docs/dev/components/core/07-declaration-build.md 至 12-diagnostics-verification.md；docs/dev/components/std/09-block-lifecycle.md 至 11-working-point-solvers.md；std/06、07、08 进一步详述运行时与 Parquet；just check-docs、just test-docs 通过（19 项文档单测、18 个教学示例、API 漂移）；Standards/Spec 补审无遗留；git diff --check 与 itemark check 通过。
---

## 目标

扩充 core/std 开发者手册：源码调用链、关键结构与不变量、扩展连带影响、故障定位及真实验证入口，增加主题子文档并保持原概览导航。

## 验收

核心论述逐项可追溯源码；新增页全部登记、互链并有阅读次序；规范与需求独立审阅；根 check-docs/test-docs 通过，不改变运行实现。

## 当前下一步

已完成，无待办。

## 进展

用户要求暂停调查跨模型加密消息；OpenCodex 配置后 Qwen high 的初始任务和补充消息明文校验通过，现已按用户指令恢复。一位 Qwen high、两位 Luna 分别承担互不重叠的八个新增章节。
Qwen 收集证据后未实际写入章节，用户要求停止，已中断。已完成的 core 后端/ABI/产物与 std 专题保留，由 Luna 接手 07/08。首次 Standards 审阅发现示例路径不完整，已补 Root 前缀；Spec 提出的 07/08 缺页由接手任务补齐。文档工具 19 项单元测试已通过。
Luna 完成 07/08，导航缺页已补齐。源码审阅修正 Root 路径、StateSpace 实例名参数位置、声明/诊断边界与测试覆盖描述。test-docs 首次因 std/09 图节点名 call 是 Mermaid 保留语法而失败，单项复跑确认后改名 evaluate_model，重新运行完整 test-docs 全部通过；19 项单测、18 个教学示例、API 漂移及全部图示通过。未运行包级 Python/Rust 全量测试（本次仅文档改动）。
用户已授权将本轮与上一轮文档及 Itemark 改动提交并推送到 main。

## 历史进展
