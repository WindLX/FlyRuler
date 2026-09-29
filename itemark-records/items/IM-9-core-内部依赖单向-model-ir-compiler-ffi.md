---
id: IM-9
kind: fact
group: core
title: core 内部依赖单向：model → ir → compiler → ffi
source: packages/fly_ruler_core/src/ffi/compiled.rs:14-28; packages/fly_ruler_core/src/compiler/artifact.rs:18-23; packages/fly_ruler_core/src/ir/interface.rs:6-11
source_kind: 源码
verification: verified
---

## 事实陈述

core 内部按 `model`（System/Block/Port/Topology 数据结构）→ `ir`（SystemIr/ExprNode/OpRegistry）→ `compiler`（七步管线与 artifact）→ `ffi`（PyO3 绑定）分层，依赖只能自上而下：`ffi` 调用 `compiler`、`compiler` 调用 `ir`、`ir` 调用 `model`。FFI 层只做类型与生命周期映射、不承载核心算法，Python 声明层直接写 Rust `PyIrBuilder`，而不是绕过 FFI 触碰内部结构。
