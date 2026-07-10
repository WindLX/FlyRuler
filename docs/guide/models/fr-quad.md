# fr_quad

`fr_quad` 是一个基于 FlyRuler 的四旋翼六自由度模型。它把电机动态、桨叶推力/力矩、机体系阻力、重力和刚体 6-DOF 动力学拆成可组合 Block，适合做结构验证、悬停配平、后端比较和控制律原型。

## 模型边界

| 部分   | 说明                                              |
| ------ | ------------------------------------------------- |
| 电机   | 归一化命令到 PWM/RPM，一阶转速动态                |
| 气动力 | RPM 查表推力、X 架力矩分配、简化二次阻力          |
| 重力   | `ConstantGravity` 输出 NED 重力力，再旋转到机体系 |
| 刚体   | `RigidBody6DOF` 推进位置、速度、SO3 姿态和角速度  |

模型不包含地面接触、电池、电调细节、复杂气动耦合、风场、传感器或控制器；这些能力可以继续作为 Block 接入。

## 顶层接口

| 向量 | 名称                   | 维度  | 说明                  |
| ---- | ---------------------- | ----- | --------------------- |
| `u`  | `motor_cmds`           | 4     | 归一化电机命令        |
| `y`  | `pos_ned`              | 3     | NED 位置，Down 为正   |
| `y`  | `vel_body` / `vel_ned` | 3 / 3 | 机体系速度与 NED 速度 |
| `y`  | `quat` / `euler`       | 4 / 3 | SO3 四元数与 Euler 角 |
| `y`  | `omega_body`           | 3     | 机体系角速度          |
| `y`  | `rpm`                  | 4     | 四个电机转速          |

## 示例

```bash
cd models/fr_quad
just check
just test
just example-free-fall
just example-hover
just example-backends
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

## 相关页面

- [RigidBody6DOF](/guide/blocks/physics/rigid-body-6dof)
- [TrimSolver](/guide/runtime/trim-solver)
- [LinearizationSolver](/guide/runtime/linearization-solver)
