---
id: IM-13
kind: fact
group: core
title: Python 可见产物用完整 path，不泄漏数字 PortId
source: packages/fly_ruler_core/AGENTS.md:14-15
source_kind: 配置
verification: verified
---

## 事实陈述

Python 侧看到的编译产物只使用完整语义路径（如 `{BlockPath}::{PortName}`），内部数字 `PortId` / `BlockId` 不跨越 FFI；resource payload 留在 Python，Rust 只接收编译元数据。这条约束让跨进程、跨工具（graph/plot 读取 artifact）引用同一端口时得到稳定且可读的名字，而不是随编译顺序变化的编号。
