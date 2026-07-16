# fr_quad

`fr_quad` 是一个基于 FlyRuler 的四旋翼六自由度模型。它把电机动态、桨叶推力/力矩、机体系阻力、重力和刚体 6-DOF 动力学拆成可组合 Block，适合做结构验证、悬停配平、后端比较和控制律原型。

## 模型边界

| 部分   | 说明                                              |
| ------ | ------------------------------------------------- |
| 电机   | 归一化命令到 PWM/RPM，一阶转速动态                |
| 气动力 | RPM 查表推力、X 架力矩分配、简化二次阻力          |
| 重力   | `ConstantGravity` 输出 NED 重力力，再旋转到机体系 |
| 刚体   | `RigidBody6DOFQuaternion` 推进位置、速度、SO3 姿态和角速度  |
| 地面   | 四点弹簧-阻尼接触、正则化库仑摩擦和接触力矩      |
| 风场   | 外部 NED 风转换到 FRD，阻力使用相对气流           |
| 不确定性 | 质量、对称惯量、逐桨推力/力矩和三轴阻力运行时参数 |
| 传感器 | 位置、速度、Euler、gyro、specific force、RPM 的19维 clean/noisy 向量 |

模型不包含三角网格地形、地效、电池、电调细节、复杂气动耦合、估计器或控制器。

## 顶层接口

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

传感器布局固定为 position `0:3`、NED velocity `3:6`、Euler `6:9`、gyro `9:12`、specific force `12:15`、RPM `15:19`。模型本身不生成随机数；Loop 或 Monte Carlo 调用方负责向 `sensor_noise` 注入样本。

运行时参数使用完整路径：`Root.mass::mass_unc(1)`、`Root.mass::inertia_unc(6)`、`Root.aero::thrust_unc(4)`、`Root.aero::drag_unc(3)`、`Root.aero::torque_unc(4)`。默认值均为零。

## 示例

```bash
cd models/fr_quad
just check
just test
just example-free-fall
just example-hover
just example-backends
just example-px4-hil --dry-run
```

典型构建：

```python
import fly_ruler_core as fr
from fr_quad import QuadSystem

builder = QuadSystem(name="Root")
model = fr.Compiler(
    fr.CompilerSpec(backend=fr.backends.numpy, integrator="rk4", dt=0.01)
).compile(builder)
```

PX4 HIL 完整链路参见 [PX4 SDK：fr_quad 完整链路示例](/guide/px4#fr-quad-完整链路示例)。

## 相关页面

- [RigidBody6DOFQuaternion](/guide/blocks/physics/rigid-body-6dof)
- [TrimSolver](/guide/runtime/trim-solver)
- [LinearizationSolver](/guide/runtime/linearization-solver)
