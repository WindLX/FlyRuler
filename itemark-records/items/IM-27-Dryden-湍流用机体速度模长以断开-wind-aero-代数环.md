---
id: IM-27
kind: fact
group: f16
title: Dryden 湍流用机体速度模长以断开 wind↔aero 代数环
source: models/fr_f16/src/fr_f16/blocks/wind.py:33
source_kind: 源码
verification: verified
---

## 事实陈述

`F16Wind` 把带剪切修正的定常风与门控 Dryden 湍流组合为风子系统，输出风相对速度 `uvw` 与风角速率 `omega`。Dryden 的 airspeed 取机体速度模长而非风修正后的 TAS，使 wind 子系统不会经由 aero 形成代数反馈环。湍流强度低于阈值时 gust 与 omega 归零。
