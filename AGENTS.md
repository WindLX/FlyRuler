# fr_evtol 工作指南

## 项目用途

`fr_evtol` 是 FlyRuler eVTOL 6-DOF 模型，用于 actuator、推进/气动、刚体动力学、多后端仿真与 fly-stick/proto 联调。模型实现应复用 std 物理与运行时能力。

## 工具链与验证

- 查看命令：`just --list`；安装：`just setup`；格式化：`just fmt`；构建：`just build`。
- 局部测试：`just test-one <path>`；项目验证：`just check`、`just test`。
- 模型 smoke：`just example-inspect`、`just example-simulate`、`just example-backends`、`just example-trim`；交付前：`just pre-commit`。

## 本项目约束

- 坐标系使用 NED/FRD，quaternion scalar-first `[w, x, y, z]`。
- 刚体动力学复用 std `RigidBody6DOF`，不复制 atmosphere、gravity 或 EOM。
- actuator/rotor 顺序、旋向、安装方向和控制映射必须显式并有数值测试。
- 状态、参数和结果访问使用完整 FlyRuler path。
- fly-stick/proto 是可选联调边界，不得成为普通模型安装或测试的必需依赖。
- backend 或向量布局变化需同步 examples、测试与文档。
- 编写 markdown 文档时，没有新段落时，不要因为行过宽而换行。
