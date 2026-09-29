---
id: IM-69
kind: fact
group: rl
title: run 生命周期与文件布局由 Experiment/ExperimentRun 独占
source: packages/fly_ruler_rl/src/fly_ruler_rl/experiment.py:37,80,260,281,348,375-405
source_kind: 源码
verification: verified
---

## 事实陈述

run 生命周期由 `Experiment` 与 `ExperimentRun` 独占：`Experiment.create_run` 生成带时间戳、tag 与 seed 的免碰撞目录，原子冻结 config.toml 并一次性建好 `RunPaths` 固定布局（config.toml / manifest.json / logs / checkpoints / artifacts / videos）；`RunManifest` 记录 seed、config SHA-256、git 信息、python/platform、依赖版本与 artifact 列表，所有路径保持 run 相对因而整个 run 目录可搬移。`ExperimentRun` 只允许 created → running → completed/failed/aborted 的显式迁移，且一个 run 只能被拥有它的 experiment 目录打开。训练循环本身不拥有这些，只向 run 注册指标与 artifact。
