# fr_quad

`fr_quad` 是一个基于 FlyRuler 的四旋翼六自由度模型。它把电机动态、桨叶推力/力矩、机体系阻力、重力和刚体 6-DOF 动力学拆成可组合 Block，适合做结构验证、悬停配平、后端比较和控制律原型。

## 模型边界

| 部分   | 说明                                              |
| ------ | ------------------------------------------------- |
| 电机   | 归一化命令到 PWM/RPM，一阶转速动态                |
| 气动力 | RPM 查表推力、X 架力矩分配、简化二次阻力          |
| 重力   | `ConstantGravity` 输出 NED 重力力，再旋转到机体系 |
| 刚体   | `RigidBody6DOFQuaternion` 推进位置、速度、SO3 姿态和角速度  |
| 地面   | 复用 std 四点弹簧-阻尼接触、正则化摩擦和接触力矩 |
| 风场   | 外部 NED 风转换到 FRD，阻力使用相对气流           |
| 不确定性 | 质量、对称惯量、逐桨推力/力矩和三轴阻力运行时参数 |
| 传感器 | 位置、速度、Euler、gyro、specific force、RPM 的19维 clean/noisy 向量 |

模型不包含三角网格地形、地效、电池、电调细节、复杂气动耦合、估计器或控制器。

## 顶层接口

编译布局固定为 `n_x=17`、`n_xdot=16`、`n_xd=0`、`n_u=26`、`n_p=20`、`n_y=103`。17 维 storage state 由 13 维刚体状态和 4 维电机 RPM 组成；SO3 quaternion 在 `xdot` 中只占 3 维 tangent。

| 向量 | 名称                   | 维度  | 说明                  |
| ---- | ---------------------- | ----- | --------------------- |
| `u`  | `motor_cmds`           | 4     | 归一化电机命令        |
| `u`  | `wind_ned`             | 3     | 外部 NED 风速         |
| `u`  | `sensor_noise`         | 19    | 标准化传感器噪声样本  |
| `y`  | `pos_ned`              | 3     | NED 位置，Down 为正   |
| `y`  | `vel_body` / `vel_ned` | 3 / 3 | 机体系速度与 NED 速度 |
| `y`  | `quat` / `euler`       | 4 / 3 | SO3 四元数与 Euler 角 |
| `y`  | `omega_body`           | 3     | 机体系角速度          |
| `y`  | `rpm`                  | 4     | 四个电机转速          |
| `y`  | `specific_force_body`  | 3     | FRD 非重力比力，供 IMU/HIL 使用 |
| `y`  | `clean_y` / `y`        | 19 / 19 | clean/noisy 传感器向量 |
| `y`  | `ground_force_body` / `ground_moment_body` | 3 / 3 | 地面合力与力矩 |
| `y`  | `ground_penetrations` / `ground_normal_forces` | 4 / 4 | 四点穿透与法向力 |
| `y`  | `ground_longitudinal_forces` / `ground_lateral_forces` | 4 / 4 | 四点水平摩擦分量 |
| `y`  | `ground_contact_count` | 1 | 当前发生穿透接触的机脚数量 |

传感器布局固定为 position `0:3`、NED velocity `3:6`、Euler `6:9`、gyro `9:12`、specific force `12:15`、RPM `15:19`。模型本身不生成随机数；Loop 或 Monte Carlo 调用方负责向 `sensor_noise` 注入样本。

运行时参数使用完整路径：`Root.mass::mass_unc(1)`、`Root.mass::inertia_unc(6)`、`Root.aero::thrust_unc(4)`、`Root.aero::drag_unc(3)`、`Root.aero::torque_unc(4)`。默认值均为零。

`motor_cmds` 和 RPM 的固定转子顺序是 front-right、rear-left、front-left、rear-right。地面 subsystem 复用 std `GroundContact`，接触点和力矩使用 FRD body offsets，参数路径是 `Root.ground.params::ground_down`；Quad 把纵向和侧向摩擦系数设为相同值以模拟各向同性机脚，GTM/F-16 则使用低滚阻与较高侧向摩擦。修改顺序、接触点或惯量约定都属于数值兼容变化。

机体系二次阻力使用 `v * smooth_abs(v, epsilon=drag_speed_epsilon)`，默认速度尺度为 `1e-3 m/s`，因此零速附近的阻力 Jacobian 有限，正常飞行区仍逼近 `v * abs(v)`。PWM、推力限制和地面接触启闭继续采用精确硬限制；不要在这些切换面要求唯一 Jacobian。

## 示例

```bash
cd models/fr_quad
just check
just test
just example-free-fall
just example-inspect
just example-simulate
just example-disturbances
just example-trim
just example-backends
```

这些离线示例都只有一个模型和一个固定频率，因此直接使用显式 `for` loop；`simulate` 用标准 `Recorder` 保存结果，`trim` 使用 std `TrimSolver` / `LinearizationSolver`，不会为了简单单速率流程引入调度框架。扩展动力学回归比较 NumPy、CasADi、native 与 JAX；JAX 测试固定使用 CPU 和 x64，避免设备选择改变数值合同。

典型构建：

```python
import fly_ruler_core as fr
from fr_quad import QuadSystem

builder = QuadSystem(name="Root")
model = fr.Compiler(
    fr.CompilerSpec(backend=fr.backends.numpy, integrator="rk4", dt=0.01)
).compile(builder)
```

## 相关页面

- [RigidBody6DOFQuaternion](/guide/blocks/physics/rigid-body-6dof)
- [GroundContact](/guide/blocks/physics/ground-contact)
- [TrimSolver](/guide/runtime/trim-solver)
- [LinearizationSolver](/guide/runtime/linearization-solver)
- [可微建模约定](/guide/differentiable-modeling)
