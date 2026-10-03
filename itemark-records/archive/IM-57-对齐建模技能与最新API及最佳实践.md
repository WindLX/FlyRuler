---
id: IM-57
kind: work
group: workspace
title: 对齐建模技能与最新API及最佳实践
status: done
completion_note: 现存 .agents 建模技能、引用及最小模型模板已对齐当前API与最佳实践；用户删除的 .codex 保持删除，未覆盖正文和现有示例。
completion_evidence: .agents/skills/flyruler-aircraft-modeling/；build/reports/modeling-skill/validation-evidence.json；临时生成项目 strict mypy 10文件、7测试、NumPy/CasADi十步轨迹、Recorder→Loader、inspect与临时/保留输出仿真、wheel/sdist；技能quick_validate及ruff通过，协调者逐文件比对最终模板与验证项目一致。
---

## 目标

对齐现存 `.agents/skills/flyruler-aircraft-modeling/` 的建模指导、引用及脚手架模板与最新 core/std API 和最佳实践。保留用户删除 `.codex/` 的改动，不重建镜像目录；与 IM-24 示例池关联，保留文档 AI 的 region 注释及并行成果。

## 验收

技能校验通过；脚手架在临时目录生成独立模型，实际安装、类型检查、测试、NumPy/CasADi 编译仿真和记录回读通过。指导覆盖根 `.build` 与嵌套构造、配置关联、统一 targets/Compiler、稳定变量视图及独立 Graph/Plot 工具。不得用计划代替实测证据。

## 当前下一步

本事项完成。模型开发使用更新后的 .agents 技能；真实API或建模约定变化时同步维护指导和可运行模板。

## 进展

已检索建模、skill、脚手架相关事项，无独立重复工作。用户明确要求技能对齐最新 API；委派 gpt-6-luna 在现存 `.agents` 范围实施，协调者核验。
协调者复核真实执行证据和模板文件：统一 Compiler/targets、根 .build 与嵌套定义、可选配置关联、完整路径及稳定变量视图、显式宿主数组转换、独立 Graph/Plot 分发已对齐。模板沿用已审阅主线的步末记录约定，回归验证新连续状态及对应输出；离散输出的旧状态语义在技能引用中明确。完整受控模板与最终生成项目逐文件一致，验证项目的本地source映射只在临时副本追加。

## 历史进展

本事项关联工作区规范化总事项 IM-1 和示例池 IM-24。
