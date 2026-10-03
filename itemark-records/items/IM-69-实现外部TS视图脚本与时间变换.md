---
id: IM-69
kind: work
group: plot
title: 实现外部TS视图脚本与时间变换
status: done
completion_note: CLI与GUI统一执行typed外部TS，新Deno子进程加载相邻模块；缺失模式及显式时间规则已交付。
completion_evidence: packages/fly_ruler/plot/server/script.ts；tests/server/view_test.ts；tests/binary/test_binary.py；Plot just test/test-binary通过。
parent: IM-54
depends_on:
- IM-66
---

## 目标

CLI与GUI共用Deno脚本执行，支持相邻模块与显式时间对齐。

## 验收

类型/执行/配置失败保留视图；缺失警告与严格模式；重载辅助模块；不改写TS。

## 当前下一步

本子项已完成，证据见完成说明与进展；后续按依赖前沿接续。

## 进展

2026-10-03：用户授权实施，创建可独立验收子项。
- 2026-10-03：CLI与GUI统一执行typed外部TS，新Deno子进程加载相邻模块；缺失模式及显式时间规则已交付。 实际验证：packages/fly_ruler/plot/server/script.ts；tests/server/view_test.ts；tests/binary/test_binary.py；Plot just test/test-binary通过。
