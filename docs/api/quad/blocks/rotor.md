# fr_quad.blocks.rotor

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

X 型四旋翼的电机/螺旋桨动力学与气动载荷。

模型使用与 PX4 兼容的 FRD 机体轴：`+x` 向前、`+y` 向右、`+z` 向下，因此螺旋桨推力沿机体 `-z` 方向。本模块中所有四元素信号一律使用固定旋翼顺序： `0` 右前（FR）、`1` 左后（RL）、`2` 左前（FL）、`3` 右后（RR）。该顺序同时决定滚转/俯仰力臂符号与偏航反扭矩符号，必须与 HITL 执行机构映射保持一致。

## 公开成员

| 名称                                              | 类型 | 定义位置 |
| ------------------------------------------------- | ---- | -------- |
| [`QuadRotorMotor`](#quadrotormotor)               | 函数 | 本页     |
| [`QuadRotorAerodynamics`](#quadrotoraerodynamics) | 函数 | 本页     |

## 定义

<a id="quadrotormotor"></a>

### `QuadRotorMotor`

```python
def QuadRotorMotor(cfg: QuadRotorConfig = _DEFAULT_CONFIG) -> None
```

把归一化指令映射为 RPM 并施加一阶电机动力学。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>QuadRotorConfig</code> | <code>_DEFAULT_CONFIG</code> | 四旋翼配置，提供指令与 PWM 区间、PWM 到 RPM 标定表和电机时间常数。 |

> [!NOTE]
>
> 每个旋翼的指令路径为 `command [-1, 1] -> 名义 PWM -> PWM/RPM 标定表 -> 目标 RPM`，转速按 `d(rpm)/dt = (target_rpm - rpm) / motor_time_constant` 演化。
>
> FlyRuler 线性插值器会在标定表之外外推，`pwm_saturation_min` 与 `pwm_saturation_max` 限定该外推区间。向低 PWM 外推可用于到达第一个实测运行点以下的电机停车状态，但外推得到的负值会在进入电机动力学前截断为零；状态约束在积分后再提供第二重非负保护。
>
> 端口：
>
> - `motor_cmds`：`(4,)` 归一化指令，固定旋翼顺序，取值 `[-1, 1]`。
> - `motor_rpms`：`(4,)` 非负转速状态，rpm。
> - `motor_rpms_out`：`(4,)` 状态直通，供气动与传感器使用，rpm。

实现位置：`models/fr_quad/src/fr_quad/blocks/rotor.py:17`

<a id="quadrotoraerodynamics"></a>

### `QuadRotorAerodynamics`

```python
def QuadRotorAerodynamics(cfg: QuadRotorConfig = _DEFAULT_CONFIG) -> None
```

由旋翼转速与相对气流速度计算 FRD 力与力矩。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>QuadRotorConfig</code> | <code>_DEFAULT_CONFIG</code> | 四旋翼配置，提供 RPM 到推力标定表、力臂、反扭矩系数、旋向与阻力系数。 |

> [!NOTE]
>
> 单旋翼推力来自实测 RPM/推力标定表，并在叠加运行时不确定度之前裁剪到 `[0, thrust_saturation_max]`；X 型的滚转与俯仰力矩为 `r_i x F_i`。螺旋桨反扭矩为 `Q_i = direction_i * k_Q * omega_i**2`，其中 `direction_i` 是作用在机体上的扭矩符号，而不是桨叶旋转方向的图示。
>
> 运行时参数 `thrust_unc`、`drag_unc` 与 `torque_unc` 分别是单旋翼推力、按轴阻力与单旋翼反扭矩的相对扰动，默认全零并裁剪到 `±relative_limit`。
>
> 该块还叠加按轴的二次机体阻力，不建模旋翼入流、桨叶挥舞、地面效应与旋翼陀螺惯量；地面接触由 `fr_quad.system` 中的独立块处理。
>
> 端口：
>
> - `motor_rpms`：`(4,)` 旋翼转速，rpm，固定旋翼顺序。
> - `vel_air_body`：`(3,)` 相对气流 FRD 速度，m/s。
> - `force_body`：`(3,)` 螺旋桨推力与阻力合力，FRD，N。
> - `moment_body`：`(3,)` 滚转、俯仰与反扭矩力矩，FRD，N*m。

实现位置：`models/fr_quad/src/fr_quad/blocks/rotor.py:83`
