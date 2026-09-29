---
id: IM-23
kind: fact
group: f16
title: 两套大气参考在 model.py 适配为同一接口
source: models/fr_f16/src/fr_f16/model.py:48
source_kind: 源码
verification: verified
---

## 事实陈述

`fr_f16` 同时维护 `pyf16` 参考近似与 std `atmos76` 两套大气，二者在 `model.py` 被适配成同一个 `AtmosResult`（对外给 SI 压力与动压，并附带 psf 兼容值）。选择由 `F16Config.atmosphere` 决定，气动与 LEF 两个消费方各自按同一配置取用。默认使用 `pyf16` 近似是为了保持与 pyf16 参考轨迹的数值兼容，`atmos76` 是可选的高精度标准大气。
