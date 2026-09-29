---
id: IM-44
kind: fact
group: graph
title: graph 保留 core 完整 path 语义与层级导航
source: toolkit/fly_ruler_graph/AGENTS.md:14
source_kind: 配置
verification: verified
---

## 事实陈述

graph 的服务端 schema 与前端 `src/types` 必须同步，端口与连接一律保持 core 的完整 path 语义（如 `owner::port_name`），层级导航通过递归 `subsystems` 实现。默认视图展示模型语义拓扑，expression mini node 只改变显示、不改变真实连接关系；子系统/面包屑导航在最终布局完成后一次性重置 viewport。
