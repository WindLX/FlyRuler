---
id: IM-47
kind: fact
group: docs
title: snippet 文件同时承担文档展示与 CI 执行两个角色
source: fly_ruler_docs/scripts/run_snippets.py:9
source_kind: 源码
verification: verified
---

## 事实陈述

`docs/snippets/*.py` 是同一份文件的双角色资产：文档用 VitePress `<<<` 语法把它内联展示为示例，CI 的 `scripts/run_snippets.py` 又把它放到所属子项目目录下用 `uv run --directory <project> python <snippet>` 真实执行。因此 snippet 必须既能被读者照抄运行，也必须在对应子项目环境里通过。未被列入 `SNIPPETS` 的文件（如 px4_sdk.py）只展示、不执行。
