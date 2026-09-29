---
id: IM-32
kind: fact
group: evtol
title: eVTOL 系统当前只接好执行机构与 std 刚体两层
source: models/fr_evtol/src/fr_evtol/system.py:14
source_kind: 源码
verification: verified
---

## 事实陈述

`eVTOLSystem` 当前只在 Root 下组合 `eVTOLActuator` 与 std `RigidBody6DOFQuaternion`（eom）两个子系统，输入仅四通道控制量 `u`。代码在"Connect the actuator outputs to the rigid body inputs"注释之后没有任何连接语句，推进/气动层整体缺失，也没有任何力/力矩送入 eom。因此该模型目前还不能由控制输入产生俯仰/滚转/偏航运动。
