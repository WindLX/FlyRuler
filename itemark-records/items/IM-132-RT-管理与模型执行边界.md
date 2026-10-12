---
id: IM-132
kind: fact
group: rt
title: RT 管理与模型执行边界
source: packages/fly_ruler_rt/host/server.rs; packages/fly_ruler_rt/worker/src/worker.cpp; packages/fly_ruler_rt/python/fly_ruler_rt/client.py; packages/fly_ruler_rt/python/fly_ruler_rt/runs.py
source_kind: 源码
verification: verified
dropped: true
---

## 事实陈述

FlyRuler RT 的 Rust host 管理模型源码构建和内部 C++ worker。Python SDK 以 RtClient、RemoteModel、DebugRun/RealtimeRun 组织用户入口；每次运行固定模型身份、UUID 与推进模式，运行管理和独占输入通道分开，反馈只表示实际步进。重置复用服务器保存的初值，创建新 UUID 的同模式对象，历史对象和记录保持旧身份。完整契约见 packages/fly_ruler_rt/docs/protocol.md 与 docs/dev/components/rt.md。

## 进展

- 2026-10-09：废弃（用户决定移除 FlyRuler RT，改为标准 ROS 2 模型节点；保留历史供参考。）
