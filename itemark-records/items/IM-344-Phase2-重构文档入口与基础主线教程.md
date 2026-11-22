---
id: IM-344
kind: work
group: docs
title: Phase 2：重构文档入口与基础主线教程
status: done
completion_note: 重构 docs/index.md 与 docs/start/{index,installation,local-docs}.md，统一升级安装版本至 fly-ruler>=0.3.3，将源码工作区与平台细节下沉至 details 容器，优化新手学习坡度。
completion_evidence: prettier --write、just _prose（221 页）、just _links（334 页）与 vitepress build（8.88s）全部通过，保留 #从源码工作区安装 等既有锚点。
---

## 目标

归属父事项 IM-342（前置：IM-343）。重构站点首页与新手主线入口（`docs/index.md`、`docs/start/index.md`、`docs/start/installation.md`、`docs/start/local-docs.md`），梳理从安装、首课跑通到进入深度指南的平滑学习曲线，消除新手坡度跃迁。

## 验收

1. 首页与 `start/` 页面口吻一致，概念引入顺序清晰，代码示例附带预期输出与直观解释。
2. 保留既有导航与锚点，通过 `just _prose`、`just _links` 与 `vitepress build`。

## 当前下一步

已完成。

## 进展

2026-11-22：完成首页与 `docs/start/` 全部 3 页重构，版本口径更新至 `fly-ruler>=0.3.3`，并通过格式、正文、链接与 VitePress 构建校验。

## 历史进展
