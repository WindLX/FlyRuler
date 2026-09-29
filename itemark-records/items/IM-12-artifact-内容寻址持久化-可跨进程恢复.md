---
id: IM-12
kind: fact
group: core
title: artifact 内容寻址持久化，可跨进程恢复
source: packages/fly_ruler_core/python/fly_ruler_core/artifact_store.py:1-17; packages/fly_ruler_core/python/fly_ruler_core/artifact_store.py:205-292
source_kind: 源码
verification: verified
---

## 事实陈述

编译结果不只是内存对象：`artifact_store` 把每个编译阶段的产物按内容寻址写入磁盘，包含 sha256 校验、锁、原子发布、manifest 与依赖图加载，因此编译结果可持久化并在后续单独恢复。依赖图按 schema-v2 递归校验 checksum 与尺寸，损坏或缺失的依赖会在加载时被拒绝，而不是带病进入后续阶段。
