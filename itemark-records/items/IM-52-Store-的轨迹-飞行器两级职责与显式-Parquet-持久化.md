---
id: IM-52
kind: fact
group: proto
title: Store 的轨迹/飞行器两级职责与显式 Parquet 持久化
source: packages/fly_ruler_proto/core/src/store.rs:1-6; packages/fly_ruler_proto/core/README.md:769-771
source_kind: 源码
verification: verified
---

## 事实陈述

`TimeSeriesStore` 的职责被明确划成两级：轨迹层只允许 append 与 query，没有轨迹删除或修改 API；飞行器层才提供 create/read/update/delete 与每机配置。持久化是显式动作——`save_to_disk` / `load_from_disk` 必须由调用方触发，core 不做隐藏 autosave；落盘为 Parquet（状态与事件以 protobuf bytes 作列）加同目录 JSON 元数据。高频写入用 DashMap 支持并发读写，保存与清空期间用短 maintenance gate 与 ingestion 解耦。
