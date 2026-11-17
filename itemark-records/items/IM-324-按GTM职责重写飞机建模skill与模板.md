---
id: IM-324
kind: work
group: workspace
title: 按GTM职责重写飞机建模skill与模板
status: done
completion_note: 按GTM职责重写skill、四份参考和最小模板；局部物理/配置、系统装配、路径、初始化与观测分离，inspect默认Graph且自动化不阻塞，已验证真实生成和安装行为。
completion_evidence: .agents/skills/flyruler-aircraft-modeling/：quick_validate通过；脚本/模板Ruff和format通过；生成项目15文件strict mypy通过，9项物理/路径/恢复/记录/跨后端/Graph测试通过；just test-examples通过；wheel和sdist构建通过，wheel仓外安装后实际编译执行通过；inspect真实Graph页面已在Edge检查渲染。日志 /tmp/fr-skill-{check,pytest,examples,build,graph-ui}.log，生成项目 /tmp/fr-skill-model-accepted。SDK测试环境以已发布0.3.1原生扩展/网页为基础叠加父仓已提交的core/std Python快照，未使用父线程正在修改的工作树；模板最低依赖0.3.2，不声称已从PyPI安装尚未发布版本。
---

## 目标

按用户确认的设计重写 flyruler-aircraft-modeling skill、参考文档与最小模板，参考当前 GTM 的职责和使用契约；inspect 默认打开 Graph，自动化不阻塞。

## 验收

生成独立模型仓，静态检查、物理与嵌套路径/保存恢复/Graph行为测试、非交互示例、wheel/sdist构建及仓外安装执行通过。只修改skill目录和本记录，不修改正在重构的core、不运行工作区pre-commit或提交。

## 当前下一步

skill更新已提交；模板默认使用已公开发布的fly-ruler>=0.3.2，可按生成项目的setup/check/test/build入口独立使用。

## 进展

2026-11-16：删除旧references和blocks/plant布局；模板新增局部BodyConfig/MassProperties、共享质量参数（避免重力与刚体两份质量）、13通道物理观测和具名effects、可重定位路径及初始化、保存搬迁示例。inspect用Graph.start返回实际URL并等待，--no-graph用于自动化。生成脚本只替换文本并排除缓存，不改父仓配置。
2026-11-17：用户授权提交skill及模板更新；复核Ruff/format通过（18个Python文件），保留此前生成项目九项真实行为与安装验收证据，修正文档的Graph CLI为serve --artifact。公开SDK0.3.2已发布，不再等待候选发行。
