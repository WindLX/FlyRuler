---
id: IM-57
kind: term
group: proto
title: producer 与 cursor subscriber
aliases: PRODUCER; CURSOR_SUBSCRIBER; 生产者; 订阅者
source: packages/fly_ruler_proto/core/proto/fly_ruler.proto:153-156; packages/fly_ruler_proto/arch.md:156-163
---

## 定义

producer 与 cursor subscriber 是 cursor 房间流的两种客户端角色：producer 单向上传飞行器状态与事件，cursor subscriber 只读接收权威多机帧与可靠事件基线而不回传飞行器数据。
