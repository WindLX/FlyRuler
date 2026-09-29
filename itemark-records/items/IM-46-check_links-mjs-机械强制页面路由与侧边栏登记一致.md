---
id: IM-46
kind: fact
group: docs
title: check_links.mjs 机械强制页面路由与侧边栏登记一致
source: fly_ruler_docs/scripts/check_links.mjs:90
source_kind: 源码
verification: verified
---

## 事实陈述

文档站的结构一致性由 `scripts/check_links.mjs` 在 CI 中强制：它既校验所有 Markdown 站内链接指向存在的页面，也解析 `.vitepress/config.mts` 中每个 sidebar `link:` 并逐个校验目标页面存在。任一目标缺失即打印 Broken internal documentation routes 并以非零状态退出。因此新增页面必须在 `.vitepress/config.mts` 登记，且路由与 Markdown 文件路径一致。
