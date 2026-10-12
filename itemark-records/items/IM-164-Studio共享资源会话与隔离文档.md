---
id: IM-164
kind: fact
group: workspace
title: Studio共享资源会话与隔离文档
source: packages/fly_ruler/studio/server/app.ts; packages/fly_ruler/studio/src/stores/studioStore.ts
source_kind: 源码
verification: verified
---

## 事实陈述

Studio由一个Deno会话持有DuckDB、资源监听与事件连接，一个Pinia承载工作区；Dockview管理文档停靠，绘图页、模型图与脚本以文档身份隔离交互状态，绘图页内网格由GridStack管理。工作区保存资源引用、各文档状态与停靠布局，不内嵌原始数据。
