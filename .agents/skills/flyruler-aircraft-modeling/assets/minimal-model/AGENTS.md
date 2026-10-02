# __MODEL_TITLE__ Model

`__MODEL_PACKAGE__` contains aircraft-specific configuration, Blocks, resources, tests, and examples.

## 事实源与入口

- **约定**：项目命令以本仓 `just --list` 为准；使用公开 `fly-ruler` core/std API，当前参考见 FlyRuler 的声明式建模、编译与后端文档。
- `src/__MODEL_PACKAGE__/`、`tests/`、`examples/` —— 本模型实现与回归

## 本目录特有边界

- **必须**：使用 SI 单位、NED 导航轴、FRD 机体系、明确的 SO(3) 表示和完整 FlyRuler 路径。
- **必须**：复用 std `RigidBody6DOFQuaternion` / `RigidBody6DOFMatrix`、重力、大气与风能力；数值表顺序、单位换算、符号约定和公共向量布局须有回归验证。
- **必须**：把随机扰动样本作为输入或参数暴露；模型内不生成随机数，外部参考数据生成与常规测试分开。
- **必须**：新增行为配回归；运行检查后只报告实际执行的命令与结果。
