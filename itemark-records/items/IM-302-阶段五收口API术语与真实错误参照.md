---
id: IM-302
kind: work
group: docs
title: 阶段五收口API术语与真实错误参照
status: done
completion_note: API任务导航、单一术语表和真实错误参照已收口；两个Python code、26个Rust检查标识与预算消息标识分别说明，代表性失败及修复和实际搜索已验收。修改未提交，未发布；诊断透传独立记录为IM-304。
completion_evidence: 2026-11-14：根check-packages/check-models/check-toolkit通过/tmp/im302-root-check.log；root check-docs（含生成API漂移）通过/tmp/im302-docs-final.log；最终站点构建暂存和链接/正文通过/tmp/im302-delivery-build.log、/tmp/im302-delivery-links.log。Rust检查行为11项通过/tmp/im302-rust-diagnostics.log，示例进程回归通过/tmp/im302-behavior-final.log；文档工具20项通过/tmp/im302-tools-tests.log，新错误教学源通过/tmp/im302-snippet.log。实际阅读服务HTML分别复制三个页面复现到独立已安装wheel环境，失败后修复和数值核验通过/tmp/im302-copied-pages.log。浏览器搜索ModelProgram、DocsServer和完整真实code命中API/术语/错误说明，/tmp/im302-search.json；桌面和移动端截图已查看，最终导航和移动端检查/tmp/im302-visual-final.log。git diff --check和itemark check通过。复用IM-301未变化的31个教学源/图示行为证据，不重跑无关全量数学或跨平台发布验收。
parent: IM-297
depends_on:
- IM-301
---

## 目标

补齐查阅路径，让教程概念、公开API和故障定位互相可达；错误参照只覆盖真实存在的稳定错误标识。

## 设计与接口

API沿用__all__公开面和Griffe生成流程，收录fly_ruler_docs服务接口但不把维护工具作为用户API；签名/参数/返回/异常含义由源码docstring维护，生成页不手工改。术语沿用既有guide/glossary.md作为唯一正文事实源，可通过导航直接到达，不为目录对称另建重复词表；已提议glossary目录只是可选布局，不要求机械搬迁。

错误参照先清点现有Rust/Python真实错误code与来源，记录触发条件、最小复现、含义、修复方法和相关API；没有稳定code的异常归排障分类，不为文档引入新错误体系、不虚构编号、不顺便重构错误实现。errors入口可同时清楚区分稳定码索引与常见故障排查。示例必须对应当前版本实际行为。

## 迁移范围

docs/api及生成器清单、guide/glossary.md、errors入口与错误条目、现有troubleshooting、导航及交叉链接；必要的公开docstring修正。新术语按根规则查重并登记已有Itemark term，不复制定义。独立子仓错误只引用其事实源，不改其实现。

## 验收

API生成与漂移一致，公开阅读API无遗漏；站点搜索能找到代表性术语/API/真实错误。至少对纳入的代表性错误实际触发并核对诊断与修复结果，其他条目逐项可追溯源码/既有行为证据。无稳定错误码的分类明确，不以页面数量充当覆盖率，不新增配置文本测试。

## 当前下一步

本阶段实现与验收完成，修改未提交；按用户后续授权进入IM-303整体交付验收。IM-304另待授权设计实施，不阻塞文档交付。

## 交付

有源码契约支撑的API、单一术语事实源、真实可核错误/排障入口，以及与学习主线一致的交叉导航。

## 进展

2026-11-14：前置IM-301已完成并按用户授权提交；开始清点实际诊断码、API与术语查阅路径。不改变错误实现，不推进IM-303。
2026-11-14：IM-301已提交5d193be。清点确认两个公开Python code（能力与算子契约），26个Rust check标识（含uninferrable_dim警告）；仅在Diagnostic注释中出现的semantic示例不作为真实条目。逐条标注当前源码分支、触发条件和修复方向；声明预算消息标识独立分类，不假设存在code属性。发现prepare仅保留message，已新建独立功能项IM-304，暂不改错误实现。
2026-11-14：新增errors入口、Python码说明和模型检查诊断页；首页/导航/既有排障与API互链。API索引改为任务查阅入口，补齐Docs serve真实异常docstring并通过just api生成；移除无内容的旧Plot TypeScript API导航。术语仍以guide/glossary.md为正文事实源，修正生命周期对象、发行包、记录与配平的陈旧描述并链接现行API，沿用既有IM-257至IM-260、IM-271/272/290等术语记录。
2026-11-14：新增core/error_contracts.py真实触发连接维度、CasADi stop_gradient能力失败、缺算子提供者，分别修复并核验输出。errors纳入既有片段收集/格式/链接/正文门禁，补充真实选源行为与进程验收；没有配置文本测试。初次strict mypy指出配置必须是BaseModel，已改为显式配置对象；初次链接检查指出中文标点锚点拼写，已修正并复查通过。
2026-11-14：API生成和漂移一致；浏览器实测检索代表性生命周期术语、Docs服务API与完整能力错误码均命中对应页面。三个错误片段从实际HTML复制，在独立已安装基础wheel环境中运行并核验修复。检查实际渲染时移除旧空Plot TypeScript API导航，将错误入口仅两项的横向表改为移动端可读列表；截图/tmp/im302-{api,errors,codes,glossary,mobile}.png已查看。临时阅读服务已关闭。全部要求范围验收通过，未实施新错误体系。
