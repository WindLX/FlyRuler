---
id: IM-7
kind: fact
group: workspace
title: Itemark 是架构事实、术语与工作事项的唯一事实源
source: AGENTS.md:16-25
source_kind: 配置
verification: verified
---

## 事实陈述

仓库架构事实、术语和今后的工作事项统一记录在根目录 `itemark/items/`，类型与域声明在根 `itemark.toml`，粒度判据与写法见 `fly_ruler_docs/docs/dev/itemark.md`。这项约定取代了过去的 Markdown 过程追踪文档：`BUG_TRACKER.md`、`ROADMAP.md` 与实验报告保持原状且不再新增，新工作以 `work` 记录推进。记录维护是人工操作，不引入 lint 工具，也不自动生成记录。
