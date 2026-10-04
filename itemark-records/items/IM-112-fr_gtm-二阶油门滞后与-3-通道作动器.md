---
id: IM-112
kind: work
group: gtm
title: fr_gtm 二阶油门滞后与 3 通道作动器
status: done
completion_note: 发动机滞后改为原始 JetCat P70 二阶状态空间，作动器由 4 路降为 3 路，配置字段为 state_matrix/input_matrix/output_matrix/time_scale/command_lower/command_upper，两尺度同一份滞后动态 c=1。
completion_evidence: models/fr_gtm/src/fr_gtm/config.py 的 EngineLagConfig；models/fr_gtm/src/fr_gtm/blocks/engine.py；tests/test_engine_lag.py 12 例通过；example-inspect 输出 x=26, xdot=25, u=29, p=33, n_y=144。
---

## 目标

`Root::u[3]` 不再进 `SimpleActuator`，改在 `Engine` 块内经过二阶状态空间得到有效油门，再走原有静态映射产出推力与安装力矩；`Aero` 只接收 3 路舵面。

## 验收

`tests/test_engine_lag.py` 覆盖 `trim_state` 不动点、阶跃 63.2%/95%/10–90%（2.346 / 4.022 / 2.774 s）、分段常值命令与 `Φ x + Γ u` 精确递推的一致性与指令钳位；`tests/test_system.py` 断言 `n_x=26`、`n_xdot=25`；`example-inspect` 输出 `x=26, xdot=25, u=29, p=33`。

## 当前下一步

改 `config.py`、`blocks/engine.py`、`blocks/aero.py`、`system.py`、`constants.py`。

## 进展

- 2026-10-04：实现完成：EngineLagConfig 与 Engine 二阶滞后落地，tests/test_engine_lag.py 12 例（含 63.2%/95%/10-90% 时间、分段常值 Φx+Γu 递推、初始反向响应 -1.2561、钳位）全绿；system.py 新增 surface_position 导出以保住控制效能 Jacobian 查询。
