---
id: IM-9
kind: work
group: docs
title: 全面重写正式文档与关键事实术语
status: in_progress
completion_note: ''
completion_evidence: ''
parent: IM-1
depends_on:
- IM-8
---

## 目标

按用户认可的样板重写十一项组件文档（core、std、graph、plot、quad、gtm、f16、evtol、proto、fly_stick、docs），每项一对用户手册页与开发者手册页；重写全部导出面的中文注释，让 API 参考按签名、参数、返回、异常与示例渲染；重建术语表与关键事实索引。RL、PX4、viz 在本轮范围之外。

## 验收

十一项组件的用途、安装、使用范式、接口、架构原理、排障、扩展与验证覆盖完整；导出面注释在 `just test-api` 与 `just test-docstrings` 下零新增缺口；术语表可检索且项目级术语登记为 Itemark term；旧说明与附件归档并退出导航与搜索；正式正文只有一个来源。

## 当前下一步

完成 IM-16 的骨架与门禁交付，把十一项骨架页与术语候选清单交用户确认，再开始逐项写正文。

## 进展

2026-10-01：按用户确认的实施方案建立事项；尚未完成验收。
- 2026-10-01：用户 2026-10-01 明确同意进入本事项；范围收敛为十一项（RL/PX4/viz 移出），并新增注释重写、术语索引与文档门禁三项要求。
- 2026-10-01：两条文档注释基线清零：`docs/scripts/api_docs_baseline.txt` 114 → 0 个对象、`docs/scripts/docstring_style_baseline.txt` 2 → 0 处；`just test` 输出「新增缺口 0 个（已知待重写 0 个对象）」「新增问题 0 处（已知 0 处）」。

## 历史进展
