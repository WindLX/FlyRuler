---
id: IM-330
kind: work
group: f16
title: 按GTM职责重构F16模型与使用层
status: done
completion_note: 完成 F16 的局部配置、纯装配、模型使用与资源职责重构，保留 HIFI 数值行为和控制效能查询；调用方、手柄示例和正式文档同步。
completion_evidence: models/fr_f16/tests/test_reference.py; models/fr_f16/tests/test_model_tools.py; models/fr_f16/tests/test_backends.py; models/fr_f16/scripts/check_install.py; models/fr_f16/tests/data/README.md; docs/dev/components/f16/01-architecture.md；55项测试、6个离线示例、手柄dry-run、独立wheel数值运行与相关门禁通过。
---

## 目标

局部配置与 components、纯装配 system、独立 init/layout、诊断 effects；保留 HIFI 表格、数值行为及 moment_aero/control_actual 控制效能查询。

## 验收

两种大气与地面冻结对照、四后端轨迹、LEF、资源、嵌套路径、原生输入、产物搬迁、Graph、记录和隔离 wheel；同步示例、手柄调用方和文档。

## 当前下一步

本项完成。

## 进展

- 2026-11-17：主体重构与调用方迁移完成：局部配置、纯装配、init/layout、资源校验及诊断 effects；保留 moment_aero/control_actual 控制效能查询。两种大气与地面三工况的四后端冻结对照共12项通过；嵌套/原生输入/Graph/搬迁/记录和手柄投影测试通过。正在跑完整模型门禁、文档及隔离安装。
- 2026-11-17：完成55项 pytest：外部 pyf16 参考、三工况四后端冻结对照、两种大气 LEF 平衡、地面支撑、资源与配置、原生输入及嵌套路径均通过；补充记录终点时间与状态回读判据通过。六个离线示例、无设备手柄 dry-run、wheel/sdist 构建及独立虚拟环境包内资源/数值执行通过（当前本机 SDK 0.3.3 wheel）。模型静态门禁、文档构建/链接/正文/API注释/漂移及22页 Mermaid 校验通过，实际架构页已渲染查看。

## 历史进展
