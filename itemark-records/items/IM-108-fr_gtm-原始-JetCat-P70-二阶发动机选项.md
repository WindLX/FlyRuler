---
id: IM-108
kind: fact
group: gtm
title: fr_gtm 原始 JetCat P70 二阶发动机选项
source: 官方:https://github.com/nasa/GTM_DesignSim gtm_design/gtm_design.slx 的 Left_Engine/Jetcat P70 Throttle Lag 子系统；gtm_design/config/AC_calcparams_T2.m
source_kind: 官方
verification: verified
---

## 事实陈述

NASA 缩比 GTM 的 JetCat P70 推力滞后是二阶状态空间 `ẋ_e = A x_e + B δ_c`、`δ = C x_e + D δ_c`，其中 `A = [[-1.336, -0.7314], [1, 0]]`、`B = [[1], [0]]`、`C = [-0.1474, 0.7314]`、`D = 0`。传递函数 `G_e(s) = C(sI - A)^{-1} B = (-0.1474 s + 0.7314) / (s² + 1.336 s + 0.7314)`，直流增益 1，极点约 `-0.668 ± 0.535j`，右半平面零点约 `+4.962 s⁻¹`。`fr_gtm` 曾把该通道按一阶作动器建模，属人为简化。
fr_gtm 通过 cfg.engine.lag = EngineLagConfig() 保留此原始模型；默认改用 FirstOrderEngineLagConfig(time_constant_s=1.5)，模型选择在声明编译时完成，见 models/fr_gtm/src/fr_gtm/config.py 与 docs/guide/components/gtm/01-build.md。
