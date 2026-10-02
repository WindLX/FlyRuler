# __MODEL_TITLE__ 模型

`__MODEL_PACKAGE__` 是最小 FlyRuler 飞行器模型基线，包含一阶推进 Block、标准重力与 `RigidBody6DOFQuaternion`。模型使用 SI 单位、NED 导航轴、FRD 机体系和标量在前的 BODY→NED 四元数。

独立项目先运行 `just setup`，再执行 `just check`、`just test`、`just example-inspect` 和 `just example-simulate`。仿真默认使用运行后自动清理的临时目录；传入 `just example-simulate --output results/baseline` 可保留编译缓存与记录。替换推进基线时，逐步加入飞机专有的质量、作动器、发动机、气动、风和传感器 Block，并保留公共向量契约与回归测试。单一固定频率仿真直接用循环；只有多速率或实时系统才使用 std `LoopTask`。

需要交互式模型拓扑或曲线工具时，按 [Graph 指南](https://github.com/WindLX/FlyRuler/blob/main/docs/guide/components/graph.md) 和 [Plot 指南](https://github.com/WindLX/FlyRuler/blob/main/docs/guide/components/plot.md) 单独安装 `fr-graph`、`fr-plot`；它们不属于该飞机模型包的依赖。

在 FlyRuler 工作区内创建模型时，将目标路径（例如 `models/fr_trainer`）加入根 `pyproject.toml` 的 `tool.uv.workspace.members`。根配置已经把 `fly-ruler` 映射到 `packages/fly_ruler`；在根目录运行 `uv lock` 和 `uv sync` 后即可使用。独立模板不设置 workspace source 覆盖。
