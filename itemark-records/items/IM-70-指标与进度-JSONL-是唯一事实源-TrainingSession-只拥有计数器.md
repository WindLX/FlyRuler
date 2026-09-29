---
id: IM-70
kind: fact
group: rl
title: 指标与进度：JSONL 是唯一事实源，TrainingSession 只拥有计数器
source: packages/fly_ruler_rl/src/fly_ruler_rl/training.py:1-10; packages/fly_ruler_rl/src/fly_ruler_rl/logging.py:29-40
source_kind: 源码
verification: verified
---

## 事实陈述

宿主侧进度与指标由 `TrainingSession` 加 `MetricsLogger` 承担，模块边界写得很明确：`TrainingSession` 只拥有 metrics writer 与单调递增计数器（TrainingProgress 记录 update、environment_steps、elapsed_seconds），不拥有模型、checkpoint、hook 或 experiment 状态，后者全部归 `ExperimentRun`。指标以 JSONL 为唯一持久事实源，CSV 由 JSONL 重新流式生成，TensorBoard 只是可视化镜像；resume 时不重写既有 JSONL 并要求 step 严格单调递增，同时把已恢复的累计墙钟时间叠加到本地单调时钟上，从而"精确续训"与"指标可追溯"是对齐的。
