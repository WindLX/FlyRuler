---
id: IM-365
kind: work
group: gtm
title: 统一 fr_gtm 输出角单位、可替换气动与配平
status: in_progress
completion_note: ''
completion_evidence: ''
---

## 目标

将角度观测输出切换和气动载荷组图替换收回 fr_gtm，复用整机与配平，并按源码职责组织测试。

## 验收

默认模型与冻结参考不变；三种输出单位保持同一动力学与传感器误差；替换气动后非零角度配平在生产模型回代成立；测试入口递归且按文件隔离；后续用 gtm_fep 实际 POLY 验收迁移。

## 当前下一步

上游已交付，等待用户阶段审查；确认后由本任务迁移 gtm_fep 的 TABLE/POLY 实例、观测转换和配平，保留控制器舵位单位与历史记录解释。

## 进展

- 2026-12-03：fr_gtm 实现 output_angles、构建期气动回调及生产模型配平回代；测试改为按源码目录归位并递归逐文件运行。just check、定向系统/配平/Proto、just example-trim、根 just check-docs 已通过。用 gtm_fep 实际 POLY 回调在 CasADi 中比对旧整机：单点含风与不确定度的状态导数、y、clean_y 一致；非零角目标配平最大残差 6.94e-15。
- 2026-12-03：fr_gtm just test 逐文件全量通过（187 项/18 个文件，含冻结参考与 NumPy/CasADi/native/JAX）。生成 GTM API 参考，根 just check-docs 含全站 API 漂移通过。
- 2026-12-03：fr_gtm 子仓 e97d57d 已推送 origin/main；提交候选保留原有未提交工作，独立快照的 Ruff 与系统/配平回归通过。
