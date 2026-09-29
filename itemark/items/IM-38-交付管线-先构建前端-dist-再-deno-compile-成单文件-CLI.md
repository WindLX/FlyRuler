---
id: IM-38
kind: fact
group: plot
title: 交付管线：先构建前端 dist 再 deno compile 成单文件 CLI
source: toolkit/fly_ruler_plot/deno.jsonc:17
source_kind: 配置
verification: verified
---

## 事实陈述

`fly_ruler_plot` 的前端（Node/Vite）与后端（Deno/Hono）分开构建，最终由 `deno compile --include dist/ --self-extracting` 把前端产物与后端打进单个可执行文件 `bin/fr-plot`（另有 Windows 目标）。该单文件 CLI 不依赖 Node/Deno 运行时，通过 `scripts/install.sh` 安装进 PATH。生产构建顺序被约束为先生成前端 `dist/`，再执行 Deno compile。
