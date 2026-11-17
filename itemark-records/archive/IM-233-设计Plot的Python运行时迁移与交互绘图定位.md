---
id: IM-233
kind: work
group: plot
title: 设计Plot的Python运行时迁移与交互绘图定位
status: done
completion_note: Plot产品定位、Python接口、呈现配置往返、大数据/Record/CLI与Graph共享边界均经用户确认；完成设计文档、术语与导航登记。仅完成设计，不表示迁移实现完成。
completion_evidence: docs/adr/0001-plot-python-runtime.md; docs/guide/glossary.md; docs/.vitepress/config.mts; 本记录用户确认进展与文档窄检查证据
---

## 目标

在本分支对话澄清Plot作为fly_ruler_std.runtime.plot的产品定位、Python接口、浏览器交互、样式代码导出和与Graph共用实现的范围；本阶段仅讨论设计，不修改Plot/Graph源码。Graph迁移由原对话的[[IM-232]]负责。

## 验收

用户确认数据绑定与视图模型、前端可编辑边界、样式代码回传范围、服务与数据生命周期及共享抽象；形成可实施的接口和验证设计。原TS脚本执行与Matplotlib代码导出按用户要求删除，不保留兼容路径。

## 当前下一步

本轮设计完成。用户授权实施后按ADR与本记录的后续实施验收推进；共享提取须在Graph候选稳定后由单一owner统一修改两端及构建/CI，不与原对话并行改写同一文件。

## 进展

2026-11-01：用户说明Graph迁移由原对话实施，本对话专门讨论Plot。明确要求数据选择迁往Python、前端删除数据选择但保留样式交互、浏览器样式可导出为Python配置代码，删除前端TS脚本支持和Matplotlib导出，移除Plot Deno后端；讨论与Graph的实际共用部分。已只读检查Graph正在实现的Starlette/Uvicorn线程生命周期与静态托管，以及Plot现有目录查询、DuckDB、脚本执行、SSE、工作区和导出设施。Record已有Loader.get_dataframe等接口可用于Python选数，不必延续前端数据目录查询器。历史设计见[[IM-54]]，其中GUI选数、TS脚本和Matplotlib导出方向被本次用户要求替代；保留历史，不覆盖Graph拥有的文件或记录。
用户确认第一轮Q1–Q4全部推荐：数组x/y为核心、Record提供便捷入口；浏览器不选文件/batch/变量，但可组织已提供曲线、隐藏/移动/拆合面板及调样式；导出完整呈现配置（布局、曲线归属、可见性、样式、标题、轴与联动），临时缩放仅显式选择才导出；首版固定数据快照，不自动监听文件或接入Recorder实时追加。Graph/Plot共享网页运行基础设施，数据与领域状态各自拥有，不直接引用graph.server。
用户确认第二轮Q5–Q8：View→Panel→line显式绘图对象，曲线标识全View唯一且独立于标签/面板；首版一般数值XY折线，支持线型/标记/阶梯，不自动对齐插值排序；导出独立的Presentation配置对象，通过view.apply显式应用，不改写分析脚本；缺失曲线引用默认报错且原视图不变，新增未被配置引用曲线保持原位置与样式。用户要求继续讨论大数据传输、Record便捷接口、CLI及Graph共享提取。
用户同意第三轮除CLI外全部推荐：按曲线/可见范围/显示分辨率请求，JSON传视图描述、float64二进制传显示数据，保留原始快照与精确读数，显示降采样覆盖尖峰和断点且不改变一般XY原序；Record提供record_line便捷入口，并补Loader无模型完整列读取；在Graph候选稳定后统一提取内部_web与资源准备函数，Graph/Plot保留各自领域数据和路由。用户提出CLI可以删除；本轮建议直接取消Plot CLI及Python工厂加载机制，只保留Python serve/start，Graph CLI不受影响。
用户确认最后一轮：取消Plot CLI及Python工厂加载器，只保留Python serve/start；Q13–Q15按推荐执行：面板默认独立、通过x_link显式联动且不自动换算；color_group只提供默认同色、单曲线可覆盖且重排不重新配色；不同浏览器标签页呈现独立，不自动写回Python或恢复会话。全部产品设计分支已收口。

## 历史进展

## 设计结论

完整设计见docs/adr/0001-plot-python-runtime.md，导航已加入Plot开发者分组；术语见[[IM-234]]与docs/guide/glossary.md。与旧[[IM-54]]相比，删除GUI选数、TS脚本和Matplotlib导出方向，改为Python定义数组与面板、浏览器组织和比较、导出Presentation对象。CLI明确取消。Graph迁移仍由[[IM-232]]原对话负责。

## 后续实施验收

1. View/Panel/line/record_line、全局曲线ID、一般非单调XY样本原序、分量/batch选择、Loader有/无模型读取及Recorder内存快照均有回归。2. 按需二进制传输与显示降采样覆盖百万点级曲线、尖峰、断点、缩放细节及原始精确读数，不把性能目标写成已实现结果。3. 浏览器验证隐藏/移动/拆合面板、颜色覆盖、x_link分组、独立标签页、标记/阶梯线与坐标轴编辑。4. 导出Python Presentation可导入并套到新数组，布局/曲线归属/实际颜色/可见性/联动一致；缺失引用原子失败、新增曲线保留、缩放范围显式纳入。5. 提取_web及共用静态资源准备后Graph/Plot两端生命周期、端口冲突、关闭、wheel/sdist与干净安装网页均验收。6. 删除Plot Deno、DuckDB、Monaco/TS、旧查询/监听/工作区/Matplotlib导出、fr-plot CLI和独立发行入口，同步版本脚本、CI/CD、安装测试、AGENTS规则、示例和用户/开发/API文档，不删除文档站仍使用的Deno。

## 证据

用户分轮明确确认Q1–Q15与CLI删除；设计与术语已落档。docs目录运行deno task test-links通过（258页），deno task test-prose通过（177页），新增ADR、术语表和导航三文件的Prettier检查通过；未运行全量just check-docs或实现功能测试，本轮未修改Plot/Graph实现。
