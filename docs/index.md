---
layout: home

hero:
  name: "FlyRuler"
  text: "飞行器动力学建模与仿真工具链"
  tagline: "Rust 内核 · Python 标准库 · 本地可视化"
  actions:
    - theme: brand
      text: 快速开始
      link: /guide/quickstart
    - theme: alt
      text: 用户手册
      link: /guide/
    - theme: alt
      text: 开发者手册
      link: /dev/

features:
  - title: 面向用户
    details: 18 个标准 Block、5 个函数库、Recorder 记录、TrimSolver 配平、RL 环境、Plot 可视化——从搭模型到看结果的完整工作流。
    link: /guide/
  - title: 面向开发者
    details: Rust 内核的拓扑模型、分析管线、PyO3 FFI 绑定；Python 标准库的后端抽象、Block 扩展、流形约束积分器。
    link: /dev/
  - title: API 参考
    details: Core Python API、Std Python API、Plot HTTP API——所有公开接口的完整签名与参数说明。
    link: /api/
---

## 文档结构

| 手册           | 适合谁                 | 入口              |
| -------------- | ---------------------- | ----------------- |
| **用户手册**   | 建模工程师、仿真使用者 | [guide/](/guide/) |
| **开发者手册** | 内核/标准库/工具贡献者 | [dev/](/dev/)     |
| **API 参考**   | 需要查接口签名的开发者 | [api/](/api/)     |

## 快速体验

```python
from fly_ruler_core import System
from fly_ruler_std.blocks.continous import StateSpace
from fly_ruler_std.backends import NumpyBackend

system = System(NumpyBackend, name="demo")
ss = system.add_block(StateSpace, name="plant",
                      config=StateSpace.Config(xdim=2, udim=1, ydim=1))
```

→ [完整教程](/guide/workflow)

## 项目组成

- `packages/fly_ruler_core` — Rust 内核，拓扑/分析/编译/Python 绑定
- `packages/fly_ruler_std` — Python 标准库，Block/Backend/Integrator/Runtime/Codegen
- `packages/fly_ruler_env` — 强化学习环境接口，支持 NumPy / CasADi / JAX 后端
- `toolkit/fly_ruler_plot` — Node/Vue 本地数据可视化工具
- `fly_ruler_docs` — VitePress 文档站
