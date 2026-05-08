---
layout: home

hero:
  name: "FlyRuler"
  text: "飞行器建模、仿真与结果检查工作区"
  tagline: "统一的核心内核、标准库与本地可视化工具链"
  actions:
    - theme: brand
      text: 快速开始
      link: /getting-started
    - theme: alt
      text: 系统架构
      link: /architecture

features:
  - title: fly_ruler_core
    details: Rust 内核，负责拓扑建模、结构分析、编译与 Python 绑定。
  - title: fly_ruler_std
    details: Python 标准库，负责标准 Block、后端抽象、积分器与结果记录。
  - title: fly_ruler_plot
    details: Node 单进程本地工具，用于浏览和分析 Parquet 仿真结果。
---

## 文档目标

本套文档面向三类读者：

- 使用 FlyRuler 进行建模与仿真的工程师
- 需要部署或集成工具链的开发者
- 参与 FlyRuler 内核、标准库或工具开发的贡献者

## 当前主线

FlyRuler 当前以三个活跃项目为主：

- `packages/fly_ruler_core`
- `packages/fly_ruler_std`
- `toolkit/fly_ruler_plot`

以下历史模块已不再作为主线交付对象：

- `packages/fly_ruler`
- `fly_ruler_link`
- `fly_ruler_link_backend`

## 阅读建议

- 想尽快跑通示例：先看 [快速开始](/getting-started)
- 想理解系统组成：看 [系统架构](/architecture)
- 想开发内核：看 [fly_ruler_core](/core)
- 想开发标准库：看 [fly_ruler_std](/std)
- 想使用结果检查工具：看 [fly_ruler_plot](/plot)
