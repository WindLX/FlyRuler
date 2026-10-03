---
id: IM-84
kind: work
group: docs
title: 补齐Plot用户与开发者及脚本API文档
status: done
parent: IM-54
depends_on:
- IM-82
- IM-83
completion_note: plot 文档补齐：用户手册重写建图与加入曲线、数据源卡片、图表与检查器、具名模板、从曲线回到模型端口、脚本权限与超时、导出与排障；开发者手册补全 22 条路由的成功响应与失败语义、CLI 新增选项、共享 UI 层约定、产物关联算法与具名模板规则；新增 docs/dev/components/plot-script-api.md 并在 VitePress 侧边栏注册。
completion_evidence: cd docs && just check EXIT 0（prettier 以 --prose-wrap never 通过、deno fmt/lint/check、ruff、mypy、_links 输出 Checked 230 formal pages、_prose 输出 Checked 155 formal pages、fr-docs check-api 缺口 0、check-docstrings 问题 0）；仓库根 just check-docs EXIT 0（含 fr-docs api-drift）。提交 cecaddb。
---

## 目标

补齐 plot 的用户、开发者与脚本 API 文档（仅 zh-CN），覆盖已知差距清单：
- guide/components/plot.md 与 dev/components/plot.md 扩写：新交互流程、数据源卡片能看到什么、端口详情、脚本编写与超时/权限、导出、排障，以及「从曲线回到模型端口」一节。
- 新增 docs/dev/components/plot-script-api.md 并在 docs/.vitepress/config.mts 注册：PlotScript/PlotContext/PlotResult、curveKey 编码、CurveStats/CurveData/CurveRef/ChartCurveStyle/ChartViewState 全字段、PlotView 可选字段、zod 默认值表、往返校验规则。
- 补状态码与响应体：PUT /api/workspace、POST /api/data、POST /api/export/python、新增 /api/artifact* 与模板路由；错误体 {detail,stack?} 与 400/404/500 的真实语义。
- 写明脚本执行模型：Deno 2.x、--no-* 与 --allow-* 白名单、超时、脚本路径按服务端 CWD、/api/script/types 是原样副本且文件名被改写。
- 写明 dataRoot 与 includeData=false 时导出目录不可搬迁。

## 验收

- cd docs && just check 与仓库根 just check-docs 全绿。
- 新页已在 config.mts 注册，check_links 不报孤儿页。
- 单行段落与 prettier --prose-wrap never 合规，不触发 check_prose 禁词表。
- 文档描述的每条路由、字段与默认值与实现一致（以实现的 zod schema 为准）。

## 当前下一步

等 IM-82 与 IM-83 的实现稳定后按其最终契约撰写，避免文档先于实现漂移。

## 进展

2026-10-03 立项：已完成差距清单（17 条路由缺状态码与响应体、错误契约、五个前端类型、脚本执行模型、shebang 缺 --allow-env 等），等待实现落地后撰写。
2026-10-03 完成：见完成说明与证据。
2026-10-03 收尾补强（bc8e795）：按实现更新 docs/guide/components/plot.md 与 docs/dev/components/plot.md 的产物根优先级，补入「数据源同级 artifacts」约定；docs 侧 just check 全绿（230 正式页链接、155 页 prose、api 缺口 0、docstring 问题 0）。

## 历史进展
