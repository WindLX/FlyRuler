---
id: IM-61
kind: fact
group: std
title: Recorder 产物契约：列由 core 变量视图决定，Parquet 与实时绘图共用布局
source: packages/fly_ruler_std/src/fly_ruler_std/runtime/record/recorder.py:22; packages/fly_ruler_std/src/fly_ruler_std/runtime/record/layout.py:23,128,159
source_kind: 源码
verification: verified
---

## 事实陈述

`Recorder` 定义了 std 与下游之间的仿真结果产物契约：公共入口接受 numpy 数组、Python 序列或 path/name 映射，在边界归一化为扁平 `float64` 行主序数组，内部只保存 numpy 负载。列名与列序由 core `CompiledModel` 的变量视图决定——x/xd/y/u/p 用各自的 infos，effect 用编译计划的 effect_layout——加上 kind 前缀与固定 kind 顺序 ("x","xd","y","u","p","effect") 组成稳定契约；Parquet 落盘与实时绘图共用同一 layout 与行构造器，所以两者列序不会漂移。CasADi 的列主序存储必须在进入这一宿主边界之前被消化，不得泄漏到 Parquet 列序。
