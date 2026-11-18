---
id: IM-329
kind: work
group: quad
title: 按GTM职责重构四旋翼模型与使用层
status: done
completion_note: 完成 fr_quad 的 GTM 风格职责重构，保持物理方程与标称标定，示例、配置与正式 API 文档同步。
completion_evidence: models/fr_quad/tests/test_reference.py; models/fr_quad/tests/test_model_tools.py; models/fr_quad/tests/data/README.md; models/fr_quad/scripts/check_install.py; docs/dev/components/quad/01-architecture.md；80项测试、6个示例、四后端冻结轨迹、wheel隔离数值执行、根静态门禁与文档门禁通过。
---

## 目标

按已讨论方案重构fr_quad：局部配置与components、纯装配system、可重定位layout、后端原生初始化/输入与主机观测、诊断effects；保留物理方程和默认标定，不改fr_f16，不增加完整飞行配平。

## 验收

重构前冻结数值对照、物理判据、四后端短轨迹、嵌套实例与独立I/O根、产物搬迁恢复、Graph与隔离wheel运行；同步示例、正式文档和API，运行相关项目门。

## 当前下一步

本项完成。

## 进展

- 2026-11-17：完成 80 项 pytest（含四后端、两类冻结轨迹逐点 1e-9 对照）、六个示例、非零输入后端比较、产物搬迁、Graph HTTP 与记录端点检查；wheel/sdist 已构建，并用当前本机 SDK 0.3.3 wheel 在隔离环境、源码目录外安装运行通过。根 check 的 check-packages 阶段、check-models、check-toolkit、check-docs 均通过；API 注释/漂移、32 个正式教学脚本、22 页 Mermaid 检查通过。

## 历史进展

- 2026-11-17：完成局部配置/components、纯装配、layout 与 init；已通过重构前空中/地面冻结轨迹的 NumPy/CasADi/JAX/native 对照，以及嵌套实例、符号输入、产物搬迁、Graph 和记录测试。正在完成正式文档、全量模型回归与独立 wheel 安装验收；索引无 fly-ruler 0.3.3，改用当前 SDK 本机构建 wheel 进行隔离安装。
