# FlyRuler

飞行器建模、仿真、控制与可视化工作区。日常建模工具统一发行为 `fly-ruler`，保留 `fly_ruler_core`、`fly_ruler_std` 导入名，包含 `fr-graph`、`fr-plot`。

从[正式文档](docs/index.md)了解能力、选择入口和运行首个完整任务。主仓管理四件套、RL、四个模型和文档；proto、PX4、操纵杆 SDK 与 Godot 可视化保留独立子模块。

当前正在实施文档与项目规范化；首个 core/std 样板必须经用户审阅同意，才继续全面重写。工作进展见 `itemark summary`，维护约束见 [AGENTS.md](AGENTS.md)。

源码开发执行 `just --list`，安装使用 `just setup`，CPU JAX 使用 `just setup-jax`。旧记录已集中到 [archive/legacy-docs](archive/legacy-docs/README.md)。
