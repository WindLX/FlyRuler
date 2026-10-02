---
id: IM-42
kind: work
group: workspace
title: 收敛根justfile的命令与注释
status: done
completion_note: root与fly-ruler命令入口、中文说明和分组边界收敛；同步规范/引用/CI，示例、自动参考回归和漂移已实际接入。
completion_evidence: build/reports/release-readiness/project-evidence.json；四个check分组及对应test分组通过，docs完整test和最新check/drift通过；just dry-run依赖展开核实。CI静态审阅通过，构建入口本地实跑；GitHub hosted工作流及非Linux平台未实测。
parent: IM-1
---

## 目标

整理root与fly_ruler的justfile：标准入口和少量分组入口、中文说明、隐藏细项转发；默认检查共享工作区/工具/文档，SDK与viz显式选择，避免重复执行并同步CI及规范引用。

## 现状

根justfile按环境、验证、显式环境、构建交付分组，保留25个可见入口；单组件转发隐藏但可直接调用。包级check/test覆盖四件套、发行工具及已交付示例；root分组避免工具重复验证。SDK环境只在显式check-sdk/test-sdk进入，文档事实源初始化仍需bootstrap。

## 验收

标准入口与中文命令说明清楚；根四个check分组、对应test分组通过，pre-commit依赖展开覆盖相同范围；root/包级规范、README、CI引用同步，五平台仅构建验收并保存产物。

## 当前下一步

命令整理完成。以各组件justfile为事实源，SDK/viz继续显式进入；五平台实测留在IM-26，正式发布留在IM-27。

## 进展

- 2026-10-02：root与包级justfile已收敛标准/分组入口，窄入口保持可直接调用并隐藏，SDK/viz显式选择；CI加入示例与生成器/漂移检查，五平台构建继续只保存产物。check-packages/models/toolkit与test-packages（Rust215、Python826/4跳过、示例6、RL36）、test-models128、Graph20与Plot7/24均通过；文档完整门禁正在最终收尾。
