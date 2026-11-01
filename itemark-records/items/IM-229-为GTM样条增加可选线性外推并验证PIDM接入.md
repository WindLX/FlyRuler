---
id: IM-229
kind: work
group: gtm
title: 为GTM样条增加可选线性外推并验证PIDM接入
status: done
completion_note: 可选线性延拓、fr_gtm配置和GTM-APG adapter均交付；新PIDM完成400批并在原gtm_ad线性模型500配对，380成功对照381，未改善性能。原生cubic外推失败记录保留。
completion_evidence: models/fr_gtm/tests/test_cubic_linear.py；packages/fly_ruler/tests/core/test_cubic_linear_extrapolation.py；docs/dev/components/gtm/02-aero-data.md；../GTM/gtm_apg/experiments/jgcd-r1/fr_gtm_report.md；../GTM/gtm_apg/results/jgcd-r1/fr_gtm/evaluation_summary.csv
---

## 目标

为GTM增加显式可选的三次样条表内插值与表外切线线性延拓，避免原生三次外推在PIDM大角速率恢复中爆炸；旧默认与core资源语义不变。

## 验收

1D与多轴的值/梯度和独立SciPy边界Taylor参考一致，表内保持原not-a-knot样条，跨边界一阶连续；真实GTM反例不再出现三次外推引起的Inf。配置、文档、相关回归通过，GTM-APG新目录可启动并在原线性GTM评估。

## 当前下一步

本次授权已完成；保留可选能力和负结果，不自动更换论文主模型或追加训练。

## 进展

用户已明确批准可选线性外推后以新tag重训；原生cubic训练第1批安全损失Inf，117批已停止并保留证据，模型与非有限转移在外部gtm_apg新实验目录。
已采用统一基函数准备：每轴增加两个线性端胞，保留域内系数/基函数；无Rust或后端运行时分支改动。13项新资源回归覆盖NumPy/CasADi/JAX/native及独立SciPy、跨角点C1；旧cubic45通过/3 CUDA跳过；真实GTM三后端4通过；core/fr相关strict mypy及文档check通过。相同首批131072转移，非有限安全项56→0。
400批Objective与最终参数有限；第220批原始梯度全非有限，按旧规则置零后AdamW继续沿用动量，已如实记录。原线性GTM 100Hz论文500配对380/116/4，对照381/116/3；新增成功3、丢失4，未缩小对PPO414成功的差距。四节点非均匀轴新增回归通过，新资源回归合计14项。
2026-11-01：审查后补齐core用户/开发文档、GTM配置入口和resources_cubic示例；示例以x³的边界切线给出6.272及非零梯度5.88，并新增真实脚本回归与目录登记。用户已授权提交；此前18项新增与45项旧cubic回归通过。
2026-11-01：隔离本次提交候选完成提交门禁，排除并行IM-230。check-packages/check-models/check-toolkit/check-docs/check-ci通过；core/std/release1747通过51环境跳过，示例59通过3环境跳过，Rust231通过，四模型均通过（含GTM新增4项），Graph/Plot及浏览器、文档28脚本和CI10项通过。完整日志：build/submission-20261101/。用户/开发/API/目录与示例同步完成，按用户授权提交。
