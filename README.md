# Quadcopter Model

`fr_quad` 是一个基于 FlyRuler 的四旋翼六自由度仿真模型。它把电机动态、桨叶推力/力矩、机体系阻力、重力和刚体 6-DOF 动力学拆成可组合的 Block，适合做结构验证、配平、控制律测试、批量仿真和后续学习控制实验。

这个模型的目标不是完整 CFD 或高保真电机电调模型，而是一个参数清晰、可微友好、可代码生成的中等复杂度飞行器模型。它保留四旋翼控制和姿态/位置动力学的核心耦合，同时让外部实验代码只面对顶层语义接口。

## Model Boundary

模型包含：

- 四个电机的一阶转速动态
- 归一化电机命令到 PWM，再到 RPM 的查表映射
- RPM 到单桨推力的查表映射
- X 架四旋翼的滚转、俯仰和偏航力矩分配
- 简化机体系二次阻力
- 常值重力，转换到机体系后与气动力合成
- 标准 `RigidBody6DOF` 刚体平动和转动方程
- SO3 姿态状态，使用 unit quaternion 存储并由积分器在流形上推进

模型不包含：

- 地面接触、碰撞、起落架或地效
- 电池电压、电调细节、桨叶动态入流
- 复杂气动耦合、叶素模型或气动干扰
- 风场、传感器、估计器、控制器
- 执行器失效、延迟、噪声和饱和以外的硬件非线性

这些部分可以继续作为额外 Block 接入现有拓扑。

## Topology

```text
motor_cmds
  -> QuadRotorMotor
  -> QuadRotorAerodynamics
       -> moment_body ---------------------> RigidBody6DOF
       -> force_body -> BodyForceSum -------^

ConstantGravity -> GravityForce -> BodyForceSum

RigidBody6DOF.vel_body_out -> QuadRotorAerodynamics.vel_body
RigidBody6DOF.quat_out     -> GravityForce.quat
```

构建入口在 `src/fr_quad/system.py`：

```python
ir = QuadSystem(rotor_config, name="quad")
model = Compiler(CompilerSpec(backend="numpy", integrator="rk4", dt=0.01)).compile(ir)
```

内部连接使用 FlyRuler 推荐的 `wire(src >> dst)` 形式：

```python
system.wire(
    rotor.motor_rpms_out >> aero.motor_rpms,
    rb.vel_body_out >> aero.vel_body,
    gravity.g_ned >> grav_force.g_ned,
    rb.quat_out >> grav_force.quat,
    aero.force_body >> force_sum.fa,
    grav_force.force_body >> force_sum.fb,
    force_sum.total >> rb.force_body,
    aero.moment_body >> rb.moment_body,
)
```

## Public Interface

### Inputs

| 名称         | 维度 | 含义                             |
| ------------ | ---- | -------------------------------- |
| `motor_cmds` | (4,) | 归一化电机命令，范围通常为 [-1, 1] |

`motor_cmds` 的四个分量对应模型内部的四个电机。当前力矩分配使用 X 架构，电机推力按 45 度臂长分解产生滚转和俯仰力矩。

### Outputs

| 名称         | 维度 | 含义                                  |
| ------------ | ---- | ------------------------------------- |
| `pos_ned`    | (3,) | NED 位置，z 轴向下为正                 |
| `vel_body`   | (3,) | 机体系速度                             |
| `vel_ned`    | (3,) | NED 系速度                             |
| `quat`       | (4,) | 姿态四元数，标量在前                   |
| `omega_body` | (3,) | 机体系角速度                           |
| `euler`      | (3,) | roll、pitch、yaw，单位 rad             |
| `rpm`        | (4,) | 电机转速，来自电机状态的测量输出        |

### States

| 名称         | 维度 | 含义                       |
| ------------ | ---- | -------------------------- |
| `pos_ned`    | (3,) | 位置状态                   |
| `vel_body`   | (3,) | 机体系速度状态             |
| `quat`       | (4,) | SO3 姿态状态，unit quaternion 存储 |
| `omega_body` | (3,) | 角速度状态                 |
| `motor_rpms` | (4,) | 四个电机的 RPM 状态        |

### Parameters

| 名称          | 维度  | 含义                                      |
| ------------- | ----- | ----------------------------------------- |
| `mass`        | (1,)  | 机体质量，同时写入刚体和重力力模块         |
| `inertia`     | (3,3) | 惯量矩阵                                  |
| `inertia_inv` | (3,3) | 惯量矩阵逆                                |
| `ref_lla`     | (3,)  | NED 坐标参考原点的 LLA                    |
| `g0`          | (1,)  | 常值重力加速度，默认来自 `ConstantGravity` |

`mass` 是一个语义 alias，会同时覆盖 `RigidBody6DOF.mass` 和 `GravityForce.mass`。这能避免用户必须知道“质量参数在两个内部 block 中各有一份”。

## Dynamics

### Motor Dynamics

`QuadRotorMotor` 将归一化命令 `motor_cmds` 映射到 PWM：

```text
pwm = (cmd - cmd_min) * (pwm_max - pwm_min) / (cmd_max - cmd_min) + pwm_min
```

随后进行 PWM 饱和，并通过一维线性插值得到目标 RPM。电机转速是一阶系统：

```text
d(rpm) / dt = (target_rpm - rpm) / motor_time_constant
```

积分后会约束 `motor_rpms >= 0`，避免电机反转。

### Aerodynamic Force and Moment

`QuadRotorAerodynamics` 使用 RPM 到推力的查表映射，每个电机推力会被限制在 `[0, thrust_saturation_max]`。总推力沿机体系负 z 方向：

```text
force_motor = [0, 0, -sum(thrusts)]
```

当前几何假设是 X 架四旋翼，臂长为 `arm_length`，滚转和俯仰力矩使用 `sin(pi/4)` 投影。偏航力矩由每个电机 RPM、`rpm_to_rads_gain`、`z_torque_coefficient` 和 `motor_directions` 合成。

机体系阻力是简化二次阻力：

```text
drag_force = -0.5 * drag_coefficient * vel_body * abs(vel_body)
```

气动力输出为：

```text
force_body = force_motor + drag_force
moment_body = motor_moments
```

### Gravity and Rigid Body

`ConstantGravity` 产生 NED 系重力加速度。`GravityForce` 使用四元数把 NED 重力转到机体系，并乘以质量得到机体系重力：

```text
force_gravity_body = rotate_ned_to_body(g_ned, quat) * mass
```

`BodyForceSum` 将气动力和重力相加后输入 `RigidBody6DOF`。刚体 Block 负责：

- NED 位置积分
- 机体系速度积分
- 四元数姿态积分
- 角速度积分
- 派生输出：Euler 角、NED 速度等

## Coordinate and Sign Conventions

- 位置使用 NED 坐标系：North、East、Down。
- `pos_ned[2] > 0` 表示向下，`pos_ned[2] < 0` 表示高于参考平面。
- 机体系采用刚体 Block 的 body 坐标约定。
- 四元数输出 `quat` 为 body 相对于 NED 的姿态表示，标量在前；它是 `SO3` 流形状态的存储表示，积分器使用 3 维角速度在流形上推进。
- 推力沿机体系负 z 方向，因此悬停时电机推力项通常为负 z，重力项在机体系中抵消它。

## Configuration

`config.toml` 分为两部分：

- `[uav_model]`: 质量和惯量矩阵
- `[fm_model]`: 电机、推力、力矩和阻力参数

关键默认参数：

| 参数                      | 默认值/来源          | 说明                 |
| ------------------------- | -------------------- | -------------------- |
| `mass`                    | `1.612868879 kg`     | 机体质量             |
| `arm_length`              | `0.205 m`            | 电机到质心臂长       |
| `motor_time_constant`     | `0.02 s`             | 电机一阶时间常数     |
| `initial_rpm`             | `5271.2117 rpm`      | 默认初始电机转速     |
| `drag_coefficient`        | `0.073`              | 简化机体系阻力系数   |
| `thrust_saturation_max`   | `13.72 N`            | 单桨推力上限         |
| `z_torque_coefficient`    | `1.779e-07`          | 偏航力矩系数         |
| `motor_directions`        | `[1, 1, -1, -1]`     | 电机旋向符号         |

配置加载入口：

```python
from pathlib import Path
from fr_quad.config import load_config

rotor_config, rb_params = load_config(Path("config.toml"))
```

`rotor_config` 用于创建电机和气动 Block，`rb_params` 可直接用顶层参数名构造参数向量：

```python
p = model.p.build({
    "mass": rb_params["mass"],
    "inertia": rb_params["inertia"],
    "inertia_inv": rb_params["inertia_inv"],
    "ref_lla": rb_params["ref_lla"],
})
```

## Basic Usage

```python
from fr_quad.blocks import QuadRotorConfig
from fr_quad.system import QuadSystem, build_initial_state
from fly_ruler_core import Compiler, CompilerSpec

config = QuadRotorConfig()
ir = QuadSystem(config, name="quad")
model = Compiler(CompilerSpec(backend="numpy", integrator="rk4", dt=0.01)).compile(ir)

x = build_initial_state(model, config)
xd = model.xd.build()
u = model.u.build({"motor_cmds": [0.0, 0.0, 0.0, 0.0]})
p = model.p.build({})

xs, ys, _effects = model.discrete_fn(0.0, x, xd, u, p, 1)
y = model.get_y(ys[0])

print(y["Root::pos_ned"])
print(y["Root::rpm"])
```

You can inspect the public model contract at runtime:

```python
model.u.refs()
model.x.refs()
model.p.refs()
model.y.refs()
```

## Trim and Simulation

`examples/hover_sim.py` demonstrates a hover trim workflow:

1. Build the model with `CompilerSpec(backend="casadi")`.
2. Use `TrimSolver` to solve a steady hover operating point.
3. Simulate small collective command offsets around the trimmed input.
4. Save results with `Recorder`.

The trim specification uses top-level semantic names:

```python
TrimSpec(
    state_value={
        "quat": [1.0, 0.0, 0.0, 0.0],
        "vel_body": [0.0, 0.0, 0.0],
        "omega_body": [0.0, 0.0, 0.0],
    },
    state_derivative={
        "motor_rpms": [0.0, 0.0, 0.0, 0.0],
    },
    input_bounds={
        "motor_cmds": ([-1.0] * 4, [1.0] * 4),
    },
)
```

`examples/free_fall.py` demonstrates the zero-throttle behavior. Because NED z is positive downward, free fall should increase `pos_ned[2]` and `vel_ned[2]`.

`examples/backend_compare.py` compiles the same model with CasADi, NumPy, and
JAX when installed. It writes `generated_casadi_flyruler.py`,
`generated_numpy_flyruler.py`, and `generated_jax_flyruler.py`, then compares
one continuous dynamics evaluation against the NumPy result.

Run examples:

```bash
uv run python examples/free_fall.py
uv run python examples/hover_sim.py
uv run python examples/backend_compare.py
```

## Files

| File                          | Description                                           |
| ----------------------------- | ----------------------------------------------------- |
| `src/fr_quad/blocks/rotor.py` | Motor dynamics, aero force/moment, gravity helpers    |
| `src/fr_quad/system.py`       | `build_quad_system` and top-level interface aliases   |
| `src/fr_quad/config.py`       | Loader from `config.toml` to model configs/parameters |
| `config.toml`                 | Physical parameters and lookup tables                 |
| `examples/free_fall.py`       | Zero-throttle free-fall example                       |
| `examples/hover_sim.py`       | Hover trim and command-offset simulation              |
| `examples/backend_compare.py` | CasADi/NumPy/JAX codegen comparison                   |

## Development

```bash
just setup
just check
just test
```

Native codegen artifacts are cached by generated source content, so repeated runs of the same CasADi model should reuse the cached module.
