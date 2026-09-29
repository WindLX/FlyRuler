---
id: IM-88
kind: fact
group: quad
title: quad 固定 rotor 顺序驱动 X 架分配
source: models/fr_quad/src/fr_quad/blocks/rotor.py:5-7
source_kind: 源码
verification: verified
---

## 事实陈述

所有四元信号的 rotor 顺序全局固定为 `[FR, RL, FL, RR]`，对应 FRD 平面位置 `(+x,+y),(-x,-y),(+x,-y),(-x,+y)`，roll/pitch 力臂符号与 yaw 反作用力矩符号都由它决定。四台电机共享同一条 PWM→RPM 与 RPM→thrust 标定曲线，电机间差异只由运行时 `thrust_unc`/`torque_unc` 表达。`motor_directions` 是施加到机体的反作用力矩符号，不是视觉旋向。
