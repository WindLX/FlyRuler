---
id: IM-89
kind: term
group: core
title: 端口路径 owner::port
aliases: 端口引用、portRef、owner::port
source: rust/src/model/path.rs:11,34；graph/server/schema.ts:21；docs/guide/runtime/recording.md:75
---

## 定义

端口引用写作 `owner::port`：owner 是块（或系统）的完整键，port 是端口短名，`::` 是 core 的 PORT_SEPARATOR（`rust/src/model/path.rs`）。
例：`Root.plant::command`、`Root::position`（系统级端口）、`Root.subsystem.gain::value`（子系统内块）。
端口声明同时带 path（编译期完整路径，身份）与 name（短名，重名时才加 owner 前缀）；端口元数据字段为 name、path、dim、dtype、kind、description、unit、manifold、representation、default_value。
