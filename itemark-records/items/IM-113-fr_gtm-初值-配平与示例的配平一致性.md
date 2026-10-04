---
id: IM-113
kind: work
group: gtm
title: fr_gtm 初值、配平与示例的配平一致性
status: done
completion_note: 从非零油门出发的入口都按 cfg.engine.lag.trim_state(throttle) 初始化滞后状态，配平解满足 ẋ_e=0。
completion_evidence: models/fr_gtm/src/fr_gtm/system.py 的 build_initial_state/build_ground_initial_state/build_stick_initial_state 增加 throttle 关键字；examples/simulate.py、disturbances.py、backend_compare.py、trim_linearize.py、fly_stick_gtm.py 同步；example-trim 收敛 max|xdot|=1.636e-15。
---

## 目标

所有从非零油门出发的入口都按配平一致值初始化二阶滞后状态，配平解满足 `ẋ_e = 0`。

## 验收

`build_initial_state` / `build_ground_initial_state` / `build_stick_initial_state` 支持 `throttle` 关键字；`example-simulate`、`example-disturbances`、`example-trim`、`example-backends`、`test-examples` 通过；`example-trim` 的 `constrained` 最大 `|xdot|` 含 `Root.engine::lag_state`。

## 当前下一步

依赖 ticket 02 完成后推进。
