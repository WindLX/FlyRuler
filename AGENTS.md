# fr_quad 工作指南

## 项目用途

`fr_quad` 是基于 FlyRuler Signal-first API 的四旋翼 6-DOF 模型，组合 rotor actuator、气动力、重力与 std `RigidBody6DOFQuaternion`，用于多后端仿真、配平和线性化示例。

## 工具链与验证

- 查看命令：`just --list`；安装：`just setup`；格式化：`just fmt`。
- 局部测试：`just test-one <path>`；项目验证：`just check`、`just test`。
- 模型 smoke：`just example-free-fall`、`just example-simulate`、`just example-trim`、`just example-backends`；交付前：`just pre-commit`。

## 本项目约束

- 坐标系使用 NED/FRD；body z 向下，推力沿 body -z。
- quaternion 为 scalar-first `[w, x, y, z]`，表示 body 相对 NED，并声明为 SO3 state。
- 刚体动力学复用 std `RigidBody6DOFQuaternion`，不在模型内复制 EOM。
- 状态、参数和结果访问使用完整 FlyRuler path，不依赖短名称猜测。
- rotor 顺序、旋向与 X-frame 力矩分配变化必须增加数值回归。
- backend 或公共模型布局变化需同步 examples、trajectory tests 与文档。
- 编写 markdown 文档时，没有新段落时，不要因为行过宽而换行。
- 对于核心数学物理类算法或者代码，一定要做出详细注释解释，并且在 `fly_ruler_docs` 里的相关文档进行深入解释和推导。