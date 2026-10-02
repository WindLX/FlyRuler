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

用户已审核通过IM-24首组，18主题新专题与覆盖证据已交付；旧two_order/plot_demo正文引用待文档负责人迁移，旧池剩余内容暂保留。IM-42跟踪正在撰写正文中的旧命令同步。IM-18～21保留审阅条件，proto由用户agent推进；IM-28/29由用户及其他AI继续撰写，IM-22等未验收项不因门禁通过关闭。

## 进展

2026-10-01：按用户确认的实施方案建立事项；尚未完成验收。
- 2026-10-01：用户 2026-10-01 明确同意进入本事项；范围收敛为十一项（RL/PX4/viz 移出），并新增注释重写、术语索引与文档门禁三项要求。
- 2026-10-01：两条文档注释基线清零：`docs/scripts/api_docs_baseline.txt` 114 → 0 个对象、`docs/scripts/docstring_style_baseline.txt` 2 → 0 处；`just test` 输出「新增缺口 0 个（已知待重写 0 个对象）」「新增问题 0 处（已知 0 处）」。
2026-10-02：最新文档完整门禁通过：226正式页、16单测、18图示无裁切、18教学脚本、API/docstring缺口0及自动参考漂移通过；保留用户新章节和region片段标记。工程专题通过真实后端/记录/原生/导出验证，正文旧命令仍需同步，门禁通过不代表所有内容已经审阅。

## 历史进展
