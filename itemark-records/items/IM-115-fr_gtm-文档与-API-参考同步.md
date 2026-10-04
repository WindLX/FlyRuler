---
id: IM-115
kind: work
group: gtm
title: fr_gtm 文档与 API 参考同步
status: done
completion_note: 用户章、开发章与 docs/api 全部同步到新结构，正文只描述当前实现。
completion_evidence: docs/guide/components/gtm.md 与 gtm/01-build.md、02-state-input.md、03-simulate.md、05-analysis.md、06-troubleshooting.md；docs/dev/components/gtm.md 与 gtm/01-architecture.md、02-aero-data.md、03-verification.md；docs/api/gtm/** 由 just -f docs/justfile api 重新生成。
---

## 目标

`docs/dev/components/gtm/` 与 `docs/guide/components/gtm*` 反映新结构，`docs/api/` 用工具重新生成。

## 验收

`just -f docs/justfile check` 通过，`just -f docs/justfile api` 已重跑且 `_drift` 无漂移，`docs/` 下无「油门是第 4 路作动器」的残留表述。

## 当前下一步

依赖 ticket 02、03 完成后推进。
