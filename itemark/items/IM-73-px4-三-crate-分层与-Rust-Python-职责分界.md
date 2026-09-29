---
id: IM-73
kind: fact
group: px4
title: px4 三 crate 分层与 Rust/Python 职责分界
source: packages/fly_ruler_px4/core/src/lib.rs:3-16
source_kind: 源码
verification: verified
---

## 事实陈述

`fly_ruler_px4` 是 Cargo workspace，分三层：`core` 拥有 MAVLink transport、编解码、连接与心跳生命周期、PX4 状态聚合、传感器合成、链路指标与 Proto 转换；`bindings/python` 是 PyO3 层，编译为扩展模块 `fly_ruler_px4._core`；`cli` 提供 `fly-ruler-px4 telemetry|diagnose` 入口。core 只公开 `config`/`frames`/`hil`/`state`/`telemetry`/`types` 六个模块，`transport` 保持私有，外部只能经客户端 API 触达。Python 包的 `__init__.py` 与 `client.py` 仅重导出 PyO3 类型并做生命周期封装，不含线程、异步或心跳逻辑。
