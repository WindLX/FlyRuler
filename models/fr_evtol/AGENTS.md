# fr_evtol

FlyRuler eVTOL 模型骨架；actuator 与刚体层已组织，推进/气动力未接齐，当前没有完整仿真能力。

## 事实源与入口

- **约定**：命令以 `just --list` 为准；安装 `just setup`，格式化 `just fmt`，构建 `just build`，测试 `just test-one <path>`，项目门 `just check` / `just test` / `just pre-commit`。
- **约定**：当前无可运行示例；example recipe 需在力/力矩连接与数值测试齐备后再恢复。
- `src/`、`tests/`、`examples/` —— 模型实现、数值回归与使用示例

## 本目录特有边界

- **必须**：坐标系用 NED/FRD，四元数为 scalar-first `[w, x, y, z]`。
- **必须**：复用 std `RigidBody6DOFQuaternion`；actuator/rotor 顺序、旋向、安装方向和控制映射显式并有数值测试。
- **必须**：状态、参数和结果访问使用完整 FlyRuler path。
- **禁止**：将 fly-stick/proto 联调依赖设为普通模型安装或测试的前置条件。
- **必须**：backend 或向量布局变化同步 examples、测试和文档。
