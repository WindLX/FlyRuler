---
id: IM-231
kind: work
group: workspace
title: 补齐RL移除遗留并提交外推功能
status: done
completion_note: 补齐RL移除的CI/安装/环境文档与历史记录，新增CI路径回归；补齐线性外推教程、原理和可执行示例，并修复Graph两处显式模块导入。按用户授权分开提交，排除IM-230和ROS2并行修改。
completion_evidence: 冻结候选完成check-packages/check-models/check-toolkit/check-docs/check-ci与test全部入口：Rust231、core/std/release1747、示例59、四模型、Graph/Plot/浏览器及文档28脚本/CI10项通过；CUDA等显式环境跳过已保留。Itemark无错误。原工作区pre-commit受并行IM-230临时测试lint阻塞，故在独立源码快照分段运行全部门禁；Node依赖复制后按CI非交互模式恢复，成功证据在build/submission-20261101/，未修改其他owner代码。
---

## 目标

完成已授权的工作区RL算法包移除，清理CI、安装/环境文档和记录分组遗留；保留历史问题的真实状态，增加CI输入路径回归。将线性外推能力和RL移除分别提交，不包含ROS2子仓教学文件及其他并行工作。

## 验收

共享安装图与命令不再引用已删除包，CI Ruff所有输入目录存在，Itemark无未知分组错误；补齐外推用户/开发文档和可执行示例，修复Graph阻塞门禁的显式模块导入，相关门禁通过后提交。

## 当前下一步

本轮已提交：Graph导入修复6cdde48、样条线性外推c91e802；RL移除与文档/CI/历史记录清理在本记录所在提交中完成。无剩余本轮开发工作；IM-230及ROS2教学修改保留给原owner，未纳入本轮提交或验收。

## 进展

CI删除不存在RL路径并新增路径存在性测试（10项CI回归通过）；安装和环境文档不再引导安装已移除包。IM-52移至workspace并归档，保留todo历史，itemark check已无错误。Graph显式.ts导入修复通过静态检查。原工作区pre-commit被正在进行的IM-230未跟踪测试lint阻塞，将隔离本次提交候选验证，排除native并发与ROS2教学修改。
2026-11-01：提交候选完整验证成功。Graph50项和8个浏览器用例通过；Plot39项及Deno45项通过，工具31项通过；全部文档门禁、图示及28个引用脚本通过。CI目录存在性10项通过，Itemark未知rl分组问题消除。未将未完成的SAC dtype修正标done，已保留归档todo。
