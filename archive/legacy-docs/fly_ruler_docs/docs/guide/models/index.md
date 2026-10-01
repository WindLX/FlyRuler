# 模型库

FlyRuler 模型库提供可直接运行的飞行器模型，用于验证内核能力、演示标准库 Block 组合方式，也可作为控制、配平、线性化和代码生成实验的起点。

## 当前模型

| 模型 | 路径 | 内容 |
| --- | --- | --- |
| [fr_quad](/guide/models/fr-quad) | `models/fr_quad` | 四旋翼 6-DOF 模型，包含电机、气动力、重力和刚体动力学 |
| [fr_gtm](/guide/models/fr-gtm) | `models/fr_gtm` | NASA Generic Transport Model，对齐 `gtm_ad` 数值行为 |
| [fr_f16](/guide/models/fr-f16) | `models/fr_f16` | HIFI F-16，保持 pyf16 气动表与冻结多后端 trajectory 回归 |
| [fr_evtol](/guide/models/fr-evtol) | `models/fr_evtol` | 实验性 eVTOL 组合模型；接口与数值行为尚未冻结，不作为稳定契约 |

## 使用约定

- 模型作为独立子模块维护，有自己的 `pyproject.toml`、`justfile`、examples 和 tests。
- 编译后的向量访问统一使用完整路径，例如 `Root.eom::vel_body`。
- 生成代码会同时输出源码、可选 `.npz` 资产和 layout markdown，便于脱离 Python 建模代码使用。

## 相关页面

- [系统搭建](/guide/system-building)
- [运行时工具](/guide/runtime)
- [Graph 工具](/guide/graph)
