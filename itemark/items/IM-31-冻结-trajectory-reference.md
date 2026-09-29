---
id: IM-31
kind: term
group: f16
title: 冻结 trajectory reference
aliases: frozen trajectory reference
source: models/fr_f16/tests/generate_pyf16_backend_reference.py:4
---

## 定义

提交进仓库、由外部 pyf16 离线生成的多后端数值回归基准（`tests/data/pyf16_backend_trajectory.npz`），常规 fr_f16 测试只读它而不导入 pyf16。
