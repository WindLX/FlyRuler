---
id: IM-239
kind: work
group: plot
title: 复核Plot迁移清理与交付链完整性
status: done
completion_note: 完成五项只读复核，确认主要迁移链路已接通，并定位三类清理/示例遗漏与远程候选验证缺口；已将收尾状态反馈至IM-238。
completion_evidence: 本记录发现与证据分节；IM-238复核进展；GitHub历史运行及当前候选状态
depends_on:
- IM-238
---

## 目标

只读复核Plot迁移的旧设施清理、CI/CD链路、示例覆盖、Itemark和justfile是否完整更新；以当前工作区候选及[[IM-238]]证据为准。

## 验收

给出有源码位置和可复现依据的遗漏项，区分本地检查与远程实际运行；不把历史Actions失败当作当前候选结果。

## 当前下一步

五轮已确认的审查发现均在IM-238修复并完成对应本地验证；远程候选验收继续由IM-237跟踪。

## 进展

- 2026-11-01：用户授权修复后，三类发现已在IM-238全部处理并完成本地复验：旧工具链/just帮助清理、移除无效版本参数、Record与配置往返教学及回归补齐；IM-238已恢复done。远程候选尚未运行，延续IM-237。
- 2026-11-01：第二次复核确认两个P2呈现遗漏：ChartPanel.vue:100-101/147/182用label而非稳定id关联ECharts图例，同面板同标签曲线会合并控制；ChartPanel.vue:109-110将横轴域固定为数据范围，x_min/x_max只传给dataZoom，用户范围无法向数据外扩展。用当前依赖ECharts SSR引擎复现：两条same标签曲线点一次图例均被过滤；数据[0,1]而配置[-5,5]，实际轴域仍[0,1]。证据results/plot-runtime-migration/second-audit-rendering.json。32项Python/资源/目录契约窄测试通过，IM-238/239记录检查通过；旧入口检索无新增清理遗漏。仅审查，不改产品源码；将修复交回IM-238，撤回其完成状态。
- 2026-11-01：第二次复核的两项P2发现已在IM-238修复并通过组件/真实浏览器回归，重建wheel/sdist并核对包内当前网页；IM-238恢复done。证据results/plot-runtime-migration/identity-range-*.log与plot-identities-ranges.png。
- 2026-11-01：第三次复核转向状态衔接，真实Python服务+Chromium复现两个P2：1.ChartPanel.vue:34-35优先返回旧ranges，滚轮缩放后再将横轴改为[-5,25]，输入显示新配置，但实际25%像素位置反算x=5.48158，而非2.5，手动范围未覆盖旧缩放。2.Inspector.vue:18-21用当前selectedCurve标记store.exact，但sample结果没有曲线身份；查询baseline.h后切换candidate.h，界面仍显示baseline样本#index1987/x3.974397/y0.734144，却标成candidate.h。证据results/plot-runtime-migration/third-audit-state.json及third-audit-stale-readout.png。审查未改产品源码；复现专用服务已关闭，IM-238重新打开承接。
- 2026-11-01：第三轮发现已由IM-238修复并通过10项前端单测、3项真实浏览器及文档/本地CI门禁。wheel/sdist重建且包含当前网页；实际截图plot-state-fixes.png显示手动范围和联动均为[-5,25]。旧响应与切换读数回归通过；IM-238恢复done。
- 2026-11-01：第四轮审查聚焦面板生命周期，复现两个P2：1.Python的旧Panel句柄在view.apply将全部曲线移到另一面板后仍允许line()成功，model.py:319-331未检查目标面板存在，新增曲线进入data/styles但没有面板归属，网页无法显示；证据fourth-audit-panel-handle.json。2.浏览器拆分panel-1→缩放→合并删除→再次拆分，新面板复用panel-1标识；view.ts:72-80合并未清ranges，57-64重建复用标识，导致新面板空范围输入却继承旧[0.90909,19.09091]窗口。真实Chromium/API证据fourth-audit-panel-state.json。证据均在results/plot-runtime-migration/。只读审查，未改产品源码；专用服务已关闭，已有有效验证不重复全量运行。
- 2026-11-01：第四轮发现已修复并完成Python/前端/真实浏览器回归和check-packages/check-toolkit/check-docs/check-ci/test-ci；当前wheel/sdist及隔离wheel窄验收通过，IM-238恢复done。证据results/plot-runtime-migration/lifecycle-*.log及plot-panel-lifecycle.png。
- 2026-11-01：第五轮审查坐标轴边界，确认一项P2：ChartPanel.vue在横轴log模式仍将含非正值的原始bounds同时传给xAxis和dataZoom。真实示例数据x=[0,20]切换log后实际轴域缩成[1,10]，正值区间(0,1)和(10,20]被截掉；在图内右边缘反算x=9.932899而非接近20。实际ECharts SSR对[0,1,10,100]同样复现max100被裁到10。证据results/plot-runtime-migration/fifth-audit-log-axis.json和.png。空/单点/常量/全断点数组的二进制显示检查未发现新增问题。只读审查未改产品源码，专用服务已关闭。
- 2026-11-01：第五轮对数横轴缺陷已在IM-238修复；Python8项、前端17项、实际浏览器新增对数路径及已有4项通过；相关根级门禁、当前wheel/sdist及隔离wheel窄验收通过，IM-238恢复done。证据log-axis-*.log与plot-log-axis.png。

## 历史进展

## 发现

1. P2文档与just帮助未清干净：justfile:86-88仍称Plot需要Deno/安装器；packages/fly_ruler/justfile:43-46仍称wheel不含Plot；RELEASING.md:57仍列Deno/version.json/README版本源；docs/guide/installation.md:82仍要求Plot Deno；docs/api/index.md:3-5仍声称存在Plot TS AST接口；docs/README.md:79对实际轻量CI覆盖描述不符。2. P2教学示例覆盖不足：examples/std/plot.py仅数组画线和网页启动，未调用record_line、Loader/Recorder、Presentation/python/apply，也没有docstring声称的step或marker示例；目录登记和单元测试不能替代实际教学路径。3. P3脚本保留失效--no-docs，其run_set只跳过已不存在的plot/README.md版本源；两个9.9.9 dry-run（有/无该参数）输出完全相同。

## 确认通过项

旧Plot server/scripts/bin/Deno配置与锁/version.json/TS示例不存在；直接依赖已无DuckDB/Monaco等旧设施；Python命令仅fr-graph，Plot资源已列入wheel。build、_test-python、test-examples均准备Graph/Plot资源；Plot本地just命令无旧dev-server/test-binary。示例目录、发行入口与资源契约相关窄测试通过，11项本地CI回归通过，两个workflow的job依赖解析有效。IM-233/234/238记录检查通过，IM-54已归档。

## 远程CI事实

2026-11-01重新读取GitHub：check-workspace最近运行38926371963创建于2026-10-16，build-wheels最近运行38747371493创建于2026-10-15，均为旧SHA，job steps=0，annotations明确付款/额度限制。当前Plot候选未提交/推送，无对应远程成功证据；旧注释不能证明当前账号仍受限。只读查询，未触发workflow或发布。

## 证据

源码位置见发现分节；只读AST检索和version dry-run证明示例/选项问题。https://github.com/WindLX/FlyRuler/actions/runs/38926371963 ; https://github.com/WindLX/FlyRuler/actions/runs/38747371493 ; 本轮相关pytest与just check-ci/test-ci输出。
