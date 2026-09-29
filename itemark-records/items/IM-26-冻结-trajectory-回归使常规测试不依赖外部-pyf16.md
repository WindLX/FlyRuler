---
id: IM-26
kind: fact
group: f16
title: 冻结 trajectory 回归使常规测试不依赖外部 pyf16
source: models/fr_f16/tests/generate_pyf16_backend_reference.py:4
source_kind: 源码
verification: verified
---

## 事实陈述

跨后端数值回归以冻结的 `tests/data/pyf16_backend_trajectory.npz` 为参考，该文件由 `tests/generate_pyf16_backend_reference.py` 从外部 pyf16 checkout 离线生成，常规测试只读 npz、不导入 pyf16。回归覆盖 numpy / casadi / native / jax 四套后端并按 pyf16 状态序比较。参考 checkout 路径由 `PYF16_PATH` 指定，参考场景变化时手动重跑生成脚本。
