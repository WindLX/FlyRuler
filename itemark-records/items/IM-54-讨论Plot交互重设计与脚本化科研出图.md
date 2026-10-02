---
id: IM-54
kind: work
group: plot
title: 讨论Plot交互重设计与脚本化科研出图
status: in_progress
completion_note: ''
completion_evidence: ''
parent: IM-1
---

## 目标

与用户讨论Plot界面和功能全面优化，定位真实使用痛点；评估TypeScript脚本控制曲线、派生数据及Matplotlib出图的需求与边界。本轮只准备事项与设计讨论，不实现UI或脚本执行器。

## 验收

共同确认关键用户任务、数据到图表的操作流程、TS脚本控制范围和运行入口、Matplotlib输出形态与复现契约；形成可以独立验收的后续实施范围，再由用户确认是否执行。

## 当前下一步

等待Q13新增运行自动重跑还是手动重跑、Q14运行标识和名称来源的用户决定；之后继续讨论GUI操作流、TS最小API与导出行为。当前仅设计，不实施Plot功能或重写界面。

## 进展

2026-10-02：用户要求新建Plot优化事项，只讨论不实现。只读调查：当前有多源/批次/列查询、多图网格、样式及缩放/工作区存档；尚无TS执行入口、派生曲线、图片导出或Matplotlib复现脚本。现状证据为packages/fly_ruler/plot/src/components/workspace/、src/types/index.ts和server/{app,data,workspace,cli}.ts；已查重，没有同范围未完成事项。
用户已确认主要任务为多次仿真对比与快速挑选组织曲线，目标是专业简洁的日常仿真查看器。加载外部 TS 文件，通过 API 配置展示曲线及样式；CLI --script 和 UI 加载共用接口；成功生成完整视图后整体应用，GUI 可继续编辑，重载脚本重建视图；最终导出可再编辑的 Matplotlib Python 代码。
用户确认后续设计：TS 按运行规则和完整变量路径批量选择，保留少数运行的显式选择；GUI 不改写原 TS，另存当前视图配置快照及 Python 代码；Matplotlib 默认以相对路径引用原始 Parquet，可选连同所用数据导出为可搬迁目录。实施仍未授权，本轮继续讨论。
用户确认时间轴默认保留 Parquet 原始 time；起点归零、时间偏移与事件对齐仅由脚本显式选择，Python 导出保留相同时间变换。缺失变量的批量匹配处理仍待确认。
用户确认批量匹配默认跳过缺失曲线并显示明确警告，可显式选择严格模式。与先前的成功后整体应用完整视图原则结合，区分可报告的缺失项与脚本/配置失败；不得静默忽略缺失。
只读核实当前Plot：server/data.ts仅扫描顶层Parquet与同名_metadata.json；server/cli.ts的Deno.watchFs只监听顶层Parquet事件并300ms debounce，通过SSE通知catalog重载，未监听仅metadata修改。useCatalogSync重载目录/结构，但未显式失效已有series缓存，需设计刷新契约时核验。Recorder元数据当前无run_name、标签或参数快照的公开约定；选择规则首版可按文件名/路径/元数据现有字段，按参数检索需要另行定义。保持讨论，不修改源码。
用户确认Q11/Q12：首版TS仅负责运行/变量选择、布局、样式和显式时间对齐，不加入新曲线计算；后续运算需要可复现的明确API。默认同变量不同运行叠加在同一面板、不同变量分面板，运行颜色跨面板一致，脚本和GUI都能重新组合。
