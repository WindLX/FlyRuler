# fr_quad

基于 Signal-first API 的四旋翼六自由度模型，用于多 backend 仿真、配平和线性化。

## 事实源与入口

- **约定**：命令以 `just --list` 为准；安装/格式化用 `just setup` / `just fmt`，测试用 `just test-one <path>`，项目门 `just check` / `just test` / `just pre-commit`。
- **约定**：模型 smoke 为 `just example-free-fall`、`just example-simulate`、`just example-trim`、`just example-backends`。
- `tests/` —— 状态轨迹、旋翼分配与跨 backend 数值回归

## 本目录特有边界

- **必须**：采用 NED/FRD，body z 向下，推力沿 body -z。
- **必须**：quaternion 为 scalar-first `[w, x, y, z]`，表示 body 相对 NED，并声明为 SO3 state。
- **必须**：复用 std `RigidBody6DOFQuaternion`，不得在模型内复制 EOM。
- **必须**：状态、参数和结果访问使用完整 FlyRuler path；rotor 顺序、旋向和 X-frame 力矩变化有数值回归。
- **必须**：backend 或公共布局变化同步 examples、trajectory tests 和文档。
