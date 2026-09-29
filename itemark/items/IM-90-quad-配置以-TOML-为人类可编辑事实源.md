---
id: IM-90
kind: fact
group: quad
title: quad 配置以 TOML 为人类可编辑事实源
source: models/fr_quad/src/fr_quad/config.py:1-8
source_kind: 源码
verification: verified
---

## 事实陈述

物理量统一 SI（除显式命名的 RPM/PWM），坐标遵循 NED 世界轴与 FRD 机体轴；`config.toml` 按 uav_model/fm_model/ground/uncertainty/sensor_noise 分节，是人类可编辑的配置事实源。Pydantic 模型提供程序化默认值并拒绝结构非法配置，`load_config()` 负责把旧的扁平 9 元惯量数组按行主序重排成 3×3 张量。离线示例故意用直接 `for` 循环推进，只有多速率实时示例才用 std 的实时 loop。
