---
id: IM-264
kind: work
group: core
title: 按运行阶段重组核心并完整撤回Torch
status: done
completion_note: A→B→C→D与下游、收口子项全部完成。规范主链为prepare→compile→runtime.bind，保存/读取/工程导出独立；Torch支持撤回，结构与旧容器清理完毕。
completion_evidence: IM-265至IM-270全部done；原设计现归档archive/legacy-docs/core/17-stage-pipeline-design.md、当前编译/运行/产物章节与生成API同步。根四组门禁和按阶段真实数值/闭包/C++/独立wheel消费验收见IM-270。正式依赖最低版本由配套发布确定；既有IM-262及显式外部环境验证保持独立范围。
depends_on:
- IM-263
---

## 目标

按正式设计完成A撤回Torch、B模型事实、C产物发布、D生成/绑定单向化及实际下游收口，减少重复对象和跨阶段往返，不以机械搬目录替代deepening。

正式设计：docs/dev/components/core/17-stage-pipeline-design.md。

## 验收

- [x] A/B/C/D及下游、最终验收子项全部完成；规范阶段由声明→准备→生成→绑定→执行构成，保存/纯读/工程为分支。
- [x] 规范interface为compiler.prepare/compile、artifacts.open/read_program/read_target/save、runtime.bind、projects.export；不留旧入口shim。
- [x] 保留NumPy/CasADi/JAX/native batch/C++/PX4数值、AD、资源和ABI；Rust/积分/非Torch数学不重写，codegen允许必要结构合同拆分。
- [x] 现行源码、示例、脚手架、文档、API生成与实际安装消费者一致，旧Torch执行明确拒绝且纯读仍可用。
- [x] 只以真实行为/数值/工程和类型证据验收，复用同一候选有效检查，不恢复配置/源码快照测试。

## 阶段 interface 与责任

一个阶段的实施owner负责其实现、直接调用者和窄验证；B/C提供D需要的数据与发布落点，C/D共享写区串行交付。用户确认设计后再安排实施，不在当前规划中分配并行写区。

## 修改与下游范围

core Python及受影响codegen/std/模型/ROS2/工具/文档；不改用户手写ROS节点，不制造未引用SDK改动。前存冻结数学缺陷另见[[IM-262]]，不是此项目的隐式依赖。

## 当前下一步

本轮实施完成；配套发行版本与Windows/ROS/PX4等显式环境验证在对应发布/运行任务中继续。

## 进展

2026-11-11：已形成详细设计与验收契约，本项待实施；本轮仅设计，不移动、删除或修改业务实现。
- 2026-11-11：详细设计交付；just check-docs通过，最终页面调整后站点构建、链接与正文门禁通过；单张pipeline图已用Chromium实际渲染并目视检查。仅修改正式设计、导航、术语及IM记录，未开始业务实施。
- 2026-11-11：A已完成并进入B。保留后端行为组222通过；一处既有测试错误要求保存CasADi图导出仍重新验证codegen provider，已收窄为从ModelProgram重lowering必须验证，定点3通过。没有改动数学实现或削减实际数值断言。
- 2026-11-11：B已完成并进入C。目录按模型事实、编译选项、操作环境、声明类型及执行adapter重组；SourceAssets恢复无全局注册、单一host初值打包及原native资源选择性加载均有行为证据。配置/源码布局快照测试删除1项，未新增配置文本测试。

## 历史进展

## 实施分解

- A：[[IM-265]]
- B：[[IM-266]]
- C：[[IM-267]]
- D：[[IM-268]]
- downstream：[[IM-269]]
- closure：[[IM-270]]

## 依赖与设计

详细设计：docs/dev/components/core/17-stage-pipeline-design.md。

A→B→C→D；D同时消费B/C接口；下游与收口按实际交付前置。父事项为待实施，不把详细设计交付当作重构完成。

已有评估：[[IM-263]]；独立冻结数学缺陷：[[IM-262]]，不新增为本事项依赖。
