---
id: IM-68
kind: fact
group: rl
title: checkpoint 双协议：safetensors 权重与 Orbax 快照，共用索引作完整性边界
source: packages/fly_ruler_rl/src/fly_ruler_rl/checkpoint.py:3-14,37,141
source_kind: 源码
verification: verified
---

## 事实陈述

checkpoint 层刻意让两种恢复保证不同的格式并存：safetensors 只存命名的模型数组，可移植、适合部署/评估/迁移学习但不能续训优化器；Orbax snapshot 存 NNX state 加任意 runtime PyTree，可精确续训，但恢复时必须提供结构、shape、dtype 完全一致的模板。两者共用旁边的 `checkpoint_index.json` 作为完整性边界——索引记录 config 与 structure 哈希、在数据落盘后原子重写，并从不覆盖既有文件；索引条目本身是不可变记录，加载时严格校验路径相对、无 ".." 与 schema_version 一致。选择哪种格式因此等价于在"可移植"与"可整段恢复"之间做明确取舍。
