---
id: IM-165
kind: fact
group: plot
title: Studio记录到模型的精确单向追溯
source: packages/fly_ruler/studio/server/model_artifact.ts
source_kind: 源码
verification: verified
dropped: true
---

## 事实陈述

仿真记录的artifact_key只在已登记产物中解析，并沿清单声明依赖得到已校验系统快照；模型视图与变量追溯复用该快照。只有系统身份、完整端口路径与分量可精确确认时才开放数据到模型的跳转，不反向查询曲线，也不通过向上猜目录或扫盘补全关联。

## 进展

- 2026-11-01：废弃（用户决定退役Studio；实现及分支删除，保留本记录作为历史，不再表示当前架构。Graph迁入std见IM-232。）
