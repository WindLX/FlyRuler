---
id: IM-8
kind: work
group: docs
title: 制作首个文档样板并等待用户审阅
status: done
completion_note: core/std 首批样板按用户认可的形态重写完成，并获用户明确同意。
completion_evidence: '`cd docs && just test` 全绿（链接 123 页、正文 32 页、图示 6 页无遮挡、示例脚本 1/1、API 与注释门禁零新增）；用户 2026-10-01 审阅预览后明确同意推进 IM-9。'
parent: IM-1
depends_on:
- IM-7
---

## 目标

制作core/std渐进文档样板，包含混合状态教程、概念、公开接口与记录回读，并提供可读预览。

## 验收

NumPy/CasADi/JAX CPU x64十步轨迹、完整路径回读真实验证；预览及覆盖说明可读；用户明确同意后才完成本事项和继续后续阶段。

## 当前下一步

用户审阅 http://127.0.0.1:5317/guide/quickstart 与 http://127.0.0.1:5317/ ，以及根 CONTRIBUTING.md 的文档规范；收到明确同意后才完成本项并启动 IM-9。

## 进展

2026-10-01：按用户确认的实施方案建立事项；尚未完成验收。
- 2026-10-01：11页正式样板与唯一可执行教学源完成；三后端CPU x64十步及Parquet回读通过。独立读者只用文档和公开接口完成任务，Graph/Plot真实HTTP读取通过；已修订serve命令和Scalar index说明。待用户明确审阅同意。
- 2026-10-01：按用户确认的文风与信息架构重写为「用户手册 / 开发者手册 / API 参考」三分法，`docs/api/` 由 griffe 生成并纳入仓库，工作区导航与文档规范迁出文档站到根 README 与 CONTRIBUTING.md；待用户明确同意。
- 2026-10-01：用户审阅 http://127.0.0.1:5317/ 与根 CONTRIBUTING.md 后明确同意，样板阶段结束；IM-9 转为进行中并拆出 IM-16..IM-24。

## 历史进展
