---
id: IM-48
kind: fact
group: docs
title: 文档站的三道机械门：链接、snippet、production build
source: fly_ruler_docs/justfile:29
source_kind: 配置
verification: verified
---

## 事实陈述

`fly_ruler_docs` 的 `just test` 依次执行 test-links、test-snippets 与 build，分别对应站内链接/sidebar 校验、snippet 真实执行、VitePress production build。文档的 `just check` 就是 build，`just pre-commit` 是 check 加 test。这三道门是文档改动的唯一机械验证入口，数学公式、代码块语言与命令都必须过 production build。
