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
- 外部 NED 风场到 FRD 的转换和相对气流阻力
- 常值重力，转换到机体系后与气动力合成
- 默认启用的四点平面弹簧-阻尼接触和正则化库仑摩擦
- 质量、六个对称惯量元素、每桨推力/反作用力矩和三轴阻力的不确定性参数
- 位置、速度、Euler、gyro、specific force 和 RPM 的19维 clean/noisy 传感器向量
- 标准 `RigidBody6DOFQuaternion` 刚体平动和转动方程
- SO3 姿态状态，使用 unit quaternion 存储并由积分器在流形上推进

模型不包含：

- 电池电压、电调细节、桨叶动态入流
- 复杂气动耦合、叶素模型或气动干扰
- 三角网格地形、地效、估计器或控制器
- 执行器失效、延迟、噪声和饱和以外的硬件非线性

这些部分可以继续作为额外 Block 接入现有拓扑。

## Topology

```text
motor_cmds -> QuadRotorMotor -> QuadRotorAerodynamics --+
wind_ned  -> ExternalWind  -> relative air velocity ----+-> force/moment sum -> RigidBody6DOFQuaternion
MassProperties -> RigidBody6DOFQuaternion + ConstantGravity ------+
GroundContact <-> rigid-body state ---------------------+
sensor_noise + rigid-body/rotor outputs -> QuadSensor -> clean_y / y
```

构建入口在 `src/fr_quad/system.py`：

```python
ir = QuadSystem(rotor_config, name="Root")
model = Compiler(
    CompilerSpec(backend=fr.backends.numpy, integrator="rk4", dt=0.01)
).compile(ir)
```

内部连接直接使用 Signal 的 `>>`：

```python
motor_cmds >> rotor.motor_cmds
rotor.motor_rpms_out >> aero.motor_rpms
(rb.vel_body_out - wind.wind_body) >> aero.vel_air_body
(aero.force_body + ground.force_body + gravity_force_body) >> rb.force_body
(aero.moment_body + ground.moment_body) >> rb.moment_body
```

## Public Interface

### Inputs

| 名称         | 维度 | 含义                             |
| ------------ | ---- | -------------------------------- |
| `motor_cmds` | (4,) | 归一化电机命令，范围通常为 [-1, 1] |
| `wind_ned` | (3,) | 外部注入的 NED 风速，单位 m/s |
| `sensor_noise` | (19,) | 按固定传感器布局排列的标准化噪声样本 |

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
| `specific_force_body` | (3,) | FRD 机体系非重力比力，供 IMU/HIL 使用 |
| `mass` / `inertia` | (1,) / (3,3) | 应用运行时不确定性后的质量属性 |
| `wind_body` / `air_velocity_body` | (3,) / (3,) | FRD 风速和相对气流 |
| `ground_force_body` / `ground_moment_body` | (3,) / (3,) | 地面合力与合力矩 |
| `ground_penetrations` / `ground_normal_forces` | (4,) / (4,) | 四个接触点穿透量与法向力 |
| `ground_longitudinal_forces` / `ground_lateral_forces` | (4,) / (4,) | 四个接触点纵向与侧向摩擦力 |
| `clean_y` / `y` | (19,) / (19,) | clean/noisy 传感器向量 |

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
| `mass_unc` | (1,) | 相对质量不确定性 |
| `inertia_unc` | (6,) | `[xx,yy,zz,xy,xz,yz]` 相对惯量不确定性 |
| `thrust_unc` | (4,) | 每桨相对推力不确定性 |
| `drag_unc` | (3,) | 三轴相对阻力不确定性 |
| `torque_unc` | (4,) | 每桨相对反作用力矩不确定性 |
| `ground_down` | (1,) | 平地的 NED Down 坐标 |
| `g0` | (1,) | 常值重力加速度 |

所有不确定性参数默认为零，并按 `UncertaintyConfig.relative_limit` 截断。`MassProperties` 的输出同时连接 `RigidBody6DOFQuaternion` 和 `ConstantGravity`，避免质量重复配置。

## Dynamics

### Motor Dynamics

`QuadRotorMotor` 将归一化命令 `motor_cmds` 映射到 PWM：

```text
pwm = (cmd - cmd_min) * (pwm_max - pwm_min) / (cmd_max - cmd_min) + pwm_min
```

随后进行 PWM 饱和，并通过一维线性插值得到目标 RPM。插值器会在标定点范围外线性外推；低 PWM 外推用于覆盖“电机关闭”区域，其可能产生的负数学结果会在进入动力学之前截为零。电机转速是一阶系统：

```text
d(rpm) / dt = (target_rpm - rpm) / motor_time_constant
```

积分后还会约束 `motor_rpms >= 0`，避免电机反转。气动力入口也会再次截断负 RPM，防止 Runge–Kutta 中间阶段在状态约束生效前因为 `omega²` 产生非物理反扭矩。

### Aerodynamic Force and Moment

`QuadRotorAerodynamics` 使用 RPM 到推力的查表映射，每个电机的 nominal 推力会先被限制在 `[0, thrust_saturation_max]`，然后乘以运行时不确定性比例。因此 Monte Carlo/鲁棒性试验中的最终推力可以超过 nominal 上限；`thrust_saturation_max` 不是故障工况的硬上限。总推力沿机体系负 z 方向：

```text
force_motor = [0, 0, -sum(thrusts)]
```

当前几何假设是 X 架四旋翼，固定电机顺序为 `front-right, rear-left, front-left, rear-right`，对应 FRD 平面位置 `(+x,+y), (-x,-y), (+x,-y), (-x,+y)`。臂长为 `arm_length`，滚转和俯仰力矩由 `r_i × F_i` 得到，代码中的 `sin(pi/4)` 是 X 架臂长向 body x/y 的投影。

偏航来自桨叶气动阻力对机体的反作用力矩。先将 RPM 转为角速度，再使用平方模型：

```text
omega_i = rpm_i * (2*pi/60)
Q_i = motor_directions[i] * z_torque_coefficient * omega_i^2
M_z = sum(Q_i)
```

`z_torque_coefficient` 的单位为 `N*m/(rad/s)^2`；`motor_directions=[+1,+1,-1,-1]` 表示施加到机体 body +z 的反作用力矩符号，而不是仅用于可视化的桨叶旋转方向。四桨转速相等时净偏航力矩为零；前两路相对后两路增速时产生正 body-z 偏航力矩。默认悬停转速 `5271.2117 rpm = 552 rad/s` 下单桨反扭矩约为 `0.0542 N*m`。

机体系阻力是简化二次阻力：

```text
vel_air_body = vel_body - wind_body
drag_force = -0.5 * drag_coefficient * drag_scale * vel_air_body * abs(vel_air_body)
```

气动力输出为：

```text
force_body = force_motor + drag_force
moment_body = motor_moments
```

### Ground Contact

`GroundContact` 复用 `fly_ruler_std.blocks.physics` 的通用接触点 subsystem，将四个 FRD 机脚点变换到 NED，并与 `Root.ground.params::ground_down` 平面计算穿透。法向力由穿透弹簧和仅在压入时生效的阻尼组成；Quad 为纵向和侧向设置相同摩擦系数，从而形成各向同性机脚摩擦，GTM/F-16 则可使用低滚阻和高侧向摩擦模拟机轮。各点的 NED 力转换回 FRD 后汇总为刚体合力和绕质心力矩。`build_initial_state(..., altitude_agl_m=0)` 会求解静态支承位置和姿态。

### Sensor Layout

`sensor_noise` 是外部产生的标准化样本，模型不包含随机数生成器。固定19维布局为：

| Slice | 内容 | 单位 |
| --- | --- | --- |
| `0:3` | NED position | m |
| `3:6` | NED velocity | m/s |
| `6:9` | roll/pitch/yaw | rad |
| `9:12` | FRD gyro | rad/s |
| `12:15` | FRD specific force | m/s² |
| `15:19` | rotor RPM | rpm |

`clean_y` 是无误差真值，`y = clean_y + sensor_std * sensor_noise`。Loop、Monte Carlo 或外部传感器调度器负责选择噪声采样频率和随机种子。

### Gravity and Rigid Body

`ConstantGravity` 直接产生 NED 系重力力。系统使用四元数把它转到机体系：

```text
force_gravity_body = rotate_ned_to_body(gravity_force_ned, quat)
```

系统表达式将气动力和重力相加后输入 `RigidBody6DOFQuaternion`。刚体 Block 负责：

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

`config.toml` 包含：

- `[uav_model]`: 质量和惯量矩阵
- `[fm_model]`: 电机、推力、力矩和阻力参数
- `[ground]`: 接触点、平面、弹簧、阻尼和摩擦
- `[uncertainty]`: 运行时相对不确定性限制
- `[sensor_noise]`: 19维测量各组的一倍标准差

关键默认参数：

| 参数                      | 默认值/来源          | 说明                 |
| ------------------------- | -------------------- | -------------------- |
| `mass`                    | `1.612868879 kg`     | 机体质量             |
| `arm_length`              | `0.205 m`            | 电机到质心臂长       |
| `motor_time_constant`     | `0.02 s`             | 电机一阶时间常数     |
| `initial_rpm`             | `5271.2117 rpm`      | 默认初始电机转速     |
| `drag_coefficient`        | `0.073 kg/m`         | 简化机体系二次阻力系数 |
| `thrust_saturation_max`   | `13.72 N`            | 单桨推力上限         |
| `z_torque_coefficient`    | `1.779e-07 N*m/(rad/s)^2` | 桨叶反作用力矩系数 |
| `motor_directions`        | `[1, 1, -1, -1]`     | 机体 body +z 反作用力矩符号 |

配置加载入口：

```python
from pathlib import Path
from fr_quad.config import load_config

config = load_config(Path("config.toml"))
```

质量和惯量 nominal 值包含在配置中，运行时不确定性位于参数向量：

```python
p = model.p.default()
```

## Basic Usage

```python
from fr_quad.blocks import QuadRotorConfig
from fr_quad.system import QuadSystem, build_initial_state
import fly_ruler_core as fr

config = QuadRotorConfig()
ir = QuadSystem(config, name="Root")
model = fr.Compiler(
    fr.CompilerSpec(backend=fr.backends.numpy, integrator="rk4", dt=0.01)
).compile(ir)

x = build_initial_state(model, config, altitude_agl_m=1.0)
xd = model.xd.build()
u = model.u.build(
    {
        "Root::motor_cmds": [0.0, 0.0, 0.0, 0.0],
        "Root::wind_ned": [0.0, 0.0, 0.0],
        "Root::sensor_noise": [0.0] * 19,
    }
)
p = model.p.default()

x, xd, y, _effects = model.discrete_fn(0.0, x, xd, u, p)
y = model.y.read(y, by="path")

print(y["Root::pos_ned"])
print(y["Root::rpm"])
```

You can inspect the public model contract at runtime:

```python
model.u.infos
model.x.infos
model.p.infos
model.y.infos
```

## Trim and Simulation

`examples/trim_linearize.py` demonstrates a hover trim workflow:

1. Build the model with `CompilerSpec(backend=fr.backends.casadi)`.
2. Use `TrimSolver` to solve a steady hover operating point.
3. Linearize velocity, angular-rate and motor states around the trimmed point.

The trim specification uses complete compiled paths:

```python
TrimSpec(
    state_value={
        "Root.rb::quat": [1.0, 0.0, 0.0, 0.0],
        "Root.rb::vel_body": [0.0, 0.0, 0.0],
        "Root.rb::omega_body": [0.0, 0.0, 0.0],
    },
    state_derivative={
        "Root.rotor::motor_rpms": [0.0, 0.0, 0.0, 0.0],
    },
    input_value={
        "Root::wind_ned": [0.0, 0.0, 0.0],
        "Root::sensor_noise": [0.0] * 19,
    },
    input_bounds={
        "Root::motor_cmds": ([-1.0] * 4, [1.0] * 4),
    },
)
```

`examples/free_fall.py` demonstrates a 10 m zero-throttle drop, compliant impact, rebound and damped settling. Because NED z is positive downward, falling initially increases `pos_ned[2]` and `vel_ned[2]`.

`examples/backend_compare.py` compiles the same model with CasADi, NumPy, and JAX when installed. It writes generated backend sources and compares one continuous dynamics evaluation against the NumPy result.

Run examples:

```bash
uv run python examples/free_fall.py
uv run python examples/inspect_model.py
uv run python examples/simulate.py
uv run python examples/disturbances.py
uv run python examples/trim_linearize.py
uv run python examples/backend_compare.py
```

The offline examples deliberately use direct `for` loops: each has one model and one fixed rate, so a scheduler would hide rather than clarify the simulation. Multi-rate realtime examples in the fixed-wing models use `fly_ruler_std.runtime` Loop tasks instead.

## Files

| File                          | Description                                           |
| ----------------------------- | ----------------------------------------------------- |
| `src/fr_quad/blocks/rotor.py` | Motor dynamics and uncertain aero force/moment        |
| `fly_ruler_std.blocks.physics.GroundContact` | Shared multi-point compliant ground contact          |
| `src/fr_quad/blocks/mass.py` | Runtime mass and inertia uncertainty                   |
| `src/fr_quad/blocks/sensor.py` | Fixed-layout clean/noisy sensor model                |
| `src/fr_quad/blocks/wind.py` | External NED wind conversion                           |
| `src/fr_quad/system.py`       | `QuadSystem` and initial-state construction            |
| `src/fr_quad/config.py`       | Loader from `config.toml` to model configs/parameters |
| `config.toml`                 | Physical parameters and lookup tables                 |
| `examples/free_fall.py`       | Zero-throttle free-fall example                       |
| `examples/inspect_model.py`   | Topology, generated source, and vector layout          |
| `examples/simulate.py`        | Fixed-step nominal simulation with Recorder            |
| `examples/disturbances.py`    | Command and wind operating-point evaluations           |
| `examples/trim_linearize.py`  | Partial hover trim and linearization                   |
| `examples/backend_compare.py` | CasADi/NumPy/JAX codegen comparison                   |

## Development

```bash
just setup
just check
just test
```

Native codegen artifacts are cached by generated source content, so repeated runs of the same CasADi model should reuse the cached module.
