---
id: IM-220
kind: work
group: workspace
title: 升级fly-ruler至0.1.4并归档已完成工作
status: done
completion_note: IM-202/203已单独提交，fly-ruler的19处版本源升级0.1.4，全部既有84条done和8条dropped记录已归档，废弃事项的残留推进提示已更新；本记录随版本准备提交交付并归档。无标签、推送或发布。
completion_evidence: f50a529；packages/fly_ruler/scripts/version.py show/check；RELEASING.md；itemark-records/archive/；根just check-versions与四组静态门禁通过（/tmp/fr-v014-root-checks.log）；版本/包契约22项和附件1项回归通过（/tmp/fr-v014-version-tests.log）；cargo metadata --locked --offline与uv lock --check --offline通过。
---

## 目标

按用户授权提交既有IM-202/203发行记录，归档全部已完成和明确废弃的工作记录，并通过fly-ruler既有版本入口升级到0.1.4。仅本地提交，不创建标签、推送或发布。proto/stick保持独立版本；ROS2和Studio仍为实验组件，两个安装脚本不进入发行资产。

## 验收

1. IM-202/203单独提交，保留v0.1.3发布和安装验收证据。
2. 已done工作及明确dropped记录统一归档，保留ID、业务状态、历史与引用；不把撤销事项伪标done，不修改事实/术语的字段schema。
3. 包内just set-version 0.1.4同步19处版本源；锁文件一致，根just check-versions与版本管理回归通过。
4. 本地提交只包含本轮版本、发行准备说明与记录改动，不包含其他会话、fr_flexop或实验组件实现改动；不打标签、不推送、不发布。

## 当前下一步

本轮完成。IM-202/203已先提交为f50a529，0.1.4版本准备和归档随本记录所在提交交付。下一阶段若获用户授权，再准备并验收0.1.4正式发行产物；未创建或移动标签、推送或发布。IM-211/214/215/218等真实未结验收保留活跃，不因版本更新关闭。

## 进展

IM-202/203已独立提交为f50a529；根据用户追加要求，通过itemark archive归档全部84条既有done工作记录。逐条核对归档正文与提交前完全一致，未改变ID、业务状态或引用；非done事项、fact/term保持活跃。版本入口已将fly-ruler的19处来源升至0.1.4，proto/stick仍为0.4.0/0.1.2；根版本校验、Cargo/uv锁一致性、22项版本/包契约回归及发行附件回归通过。
追加归档IM-103至107及IM-130/131/132共8条已废弃记录；六条work的下一步改为明确不再推进，保留原业务status与dropped生命周期，不添加cancelled枚举。此前84条done记录完整迁移，当前92条历史记录已归档；本记录完成后也归档。根check-packages/check-models/check-toolkit/check-docs全部通过，API漂移通过；未为纯版本变更重复全量数值回归。RELEASING.md补齐0.1.4准备摘要及当前版本命令。
