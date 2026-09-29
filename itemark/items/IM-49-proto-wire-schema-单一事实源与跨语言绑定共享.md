---
id: IM-49
kind: fact
group: proto
title: proto wire schema 单一事实源与跨语言绑定共享
source: packages/fly_ruler_proto/core/src/pb.rs:3; packages/fly_ruler_proto/core/src/lib.rs:34; packages/fly_ruler_proto/bindings/python/src/lib.rs:21-27
source_kind: 源码
verification: verified
---

## 事实陈述

`core/proto/fly_ruler.proto` 是 FlyRuler UDP/protobuf wire schema 的唯一事实源：`core/build.rs` 在构建期由它生成 `core/src/pb.rs` 中的 `flyruler` 模块，Rust 侧直接消费；Python、Godot、MSFS 与 Web 等绑定不各自维护 schema 副本，而是复用同一份生成类型（Rust binding 直接依赖 core crate，Python 经 PyO3 暴露、Web 经 HTTP/WS 管理 API 间接消费）。协议语义版本 `PROTOCOL_VERSION` 也只定义在 core 一处并原样下发给所有绑定（例如 Python 的 `get_protocol_version`），因此 schema、版本与绑定三者不会各自漂移。协议演进只允许 additive 字段，被移除字段的 field number 与名字永久保留。
