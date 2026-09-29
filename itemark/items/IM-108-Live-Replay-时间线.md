---
id: IM-108
kind: term
group: proto
title: Live / Replay 时间线
aliases: ''
source: packages/fly_ruler_proto/arch.md:24
---

## 定义

`fly_ruler_proto` 的播放时间线：整个系统只有一条全局 Live/Replay 游标，Live 跟随实时流，Replay 在既有样本上回放并采用 previous-value hold；速度与 revision 由同一个 PlaybackController 持有，不存在按流独立的播放状态。
