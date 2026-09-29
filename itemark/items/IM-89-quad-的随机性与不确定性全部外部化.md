---
id: IM-89
kind: fact
group: quad
title: quad 的随机性与不确定性全部外部化
source: models/fr_quad/src/fr_quad/blocks/sensor.py:9-44
source_kind: 源码
verification: verified
---

## 事实陈述

fr_quad 内部不采样随机数：19 通道观测噪声由根输入 `sensor_noise(19)` 提供，模型只做真值加尺度化噪声，通道顺序为 NED 位置/速度、FRD 欧拉角/陀螺/比力，再加四路 rotor 转速。质量、惯量与推力/反作用力矩/阻力偏差则走运行时参数，按 `1+delta` 缩放并在 `relative_limit` 处截断。因此给定零噪声与零不确定性即得确定性轨迹，Monte Carlo 不需要重新编译。
