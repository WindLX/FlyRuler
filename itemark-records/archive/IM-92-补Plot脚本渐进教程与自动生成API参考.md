---
id: IM-92
kind: work
group: docs
title: 补Plot脚本渐进教程与自动生成API参考
status: done
completion_note: 已补Plot脚本渐进教程与自动TypeScript API参考，接入just api和api-drift；新增离线script init并与HTTP下载共享嵌入资源，保留用户同名文件。
completion_evidence: docs/guide/components/plot-scripting.md；docs/api/plot/index.md；docs/scripts/generate_plot_api.ts；packages/fly_ruler/plot/server/script_assets.ts；32 Vitest、50 Deno、1 Python、2 binary、19 docs tests通过；根check-toolkit/test-toolkit/check-docs/test-docs通过；教程两个完整TS例子实际执行通过。
---

## 目标

补独立Plot脚本渐进式用户教程及源码自动生成API参考，接入just api与漂移校验；新增离线fr-plot script init生成同源类型、示例与Deno检查配置。

## 验收

5174/18000无监听；教程与导航完整；API类型/字段/JSDoc由TS AST生成并覆盖传递依赖；生成与漂移回归、文档门禁通过；不覆盖既有用户修改。

## 当前下一步

本事项已完成；本地新二进制已构建，未执行安装、提交、推送或发布。

## 进展

2026-10-03：用户请求；后端已关闭，5174原已无监听，5173文档站保留。沿IM-84已交付文档继续补教程与自动生成能力。
- 2026-10-03：用户确认增加fr-plot script init：从二进制离线导出同源类型、示例与Deno检查配置；拒绝覆盖已有文件。教程改用初始化命令为第一步。
- 2026-10-03：离线初始化与HTTP下载共享嵌入资源；已新增独立用户教程及自动Plot脚本API。AST生成沿引用和继承收录完整类型，默认just api及--packages plot可生成，api-drift同步比较。19个文档工具回归通过。
- 2026-10-03：Plot check/test/build/test-binary全部通过：32 Vitest、50 Deno、1 Python、2二进制测试。离线初始化在PATH无Deno时成功；教程的两个完整TS例子经二进制实际执行，分别生成一条曲线和两面板四轨迹。根toolkit检查与测试通过。
- 2026-10-03：核对现实现发现axis字段只做schema校验与保存，图表Option和Python导出均未选择第二轴；教程与API源注释明确单轴行为，不承诺双轴绘图。本轮未修改渲染算法。
- 2026-10-03：最终根just check-docs与test-docs通过：232正式页链接、156页prose、19文档工具单测、18教学脚本与Python/Plot API漂移。Plot本机构建、2个二进制测试及根toolkit验证通过；5174/18000无监听。
