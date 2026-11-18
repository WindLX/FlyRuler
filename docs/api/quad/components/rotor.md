# fr_quad.components.rotor

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

X 型四旋翼的电机/螺旋桨动力学与气动载荷。

模型使用与 PX4 兼容的 FRD 机体轴：`+x` 向前、`+y` 向右、`+z` 向下，因此螺旋桨推力沿机体 `-z` 方向。本模块中所有四元素信号一律使用固定旋翼顺序： `0` 右前（FR）、`1` 左后（RL）、`2` 左前（FL）、`3` 右后（RR）。该顺序同时决定滚转/俯仰力臂符号与偏航反扭矩符号，必须与 HITL 执行机构映射保持一致。

## 公开成员

| 名称                                              | 类型 | 定义位置 |
| ------------------------------------------------- | ---- | -------- |
| [`MotorConfig`](#motorconfig)                     | 类   | 本页     |
| [`RotorLoadsConfig`](#rotorloadsconfig)           | 类   | 本页     |
| [`QuadRotorMotor`](#quadrotormotor)               | 函数 | 本页     |
| [`QuadRotorAerodynamics`](#quadrotoraerodynamics) | 函数 | 本页     |

## 定义

<a id="motorconfig"></a>

### `MotorConfig`

```python
class MotorConfig(BaseModel)
```

电机指令标定与一阶动态的局部配置。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>model_config</code> | — | 冻结局部结构并拒绝未知字段的 Pydantic 校验策略。 |
| <code>pwm_to_rpm_breakpoints</code> | <code>tuple[float, ...]</code> | 严格递增 PWM 轴，至少两个有限点。 |
| <code>pwm_to_rpm_table</code> | <code>tuple[float, ...]</code> | 同长度 RPM 表；范围外线性外推后裁剪非负。 |
| <code>motor_time_constant</code> | <code>float</code> | 正的一阶时间常数，s。 |
| <code>cmd_min</code> | <code>float</code> | 名义指令下限，无量纲。 |
| <code>cmd_max</code> | <code>float</code> | 名义指令上限，无量纲。 |
| <code>pwm_min</code> | <code>float</code> | 下限指令对应的 PWM。 |
| <code>pwm_max</code> | <code>float</code> | 上限指令对应的 PWM。 |
| <code>pwm_saturation_min</code> | <code>float</code> | 查表前 PWM 裁剪下限。 |
| <code>pwm_saturation_max</code> | <code>float</code> | 查表前 PWM 裁剪上限。 |

<a id="motorconfig-model_config"></a>

#### `model_config`

```python
model_config = ConfigDict(frozen=True, extra='forbid', allow_inf_nan=False, validate_default=True)
```

实现位置：`models/fr_quad/src/fr_quad/components/rotor.py:34`

<a id="motorconfig-pwm_to_rpm_breakpoints"></a>

#### `pwm_to_rpm_breakpoints`

```python
pwm_to_rpm_breakpoints: tuple[float, ...] = (1301.0, 1347.0, 1402.0, 1459.0, 1522.0, 1591.0, 1661.0, 1702.0, 1778.0, 1932.0)
```

实现位置：`models/fr_quad/src/fr_quad/components/rotor.py:37`

<a id="motorconfig-pwm_to_rpm_table"></a>

#### `pwm_to_rpm_table`

```python
pwm_to_rpm_table: tuple[float, ...] = (2847.0, 3689.0, 4585.0, 5400.0, 6400.0, 7000.0, 7800.0, 8222.0, 9300.0, 10700.0)
```

实现位置：`models/fr_quad/src/fr_quad/components/rotor.py:49`

<a id="motorconfig-motor_time_constant"></a>

#### `motor_time_constant`

```python
motor_time_constant: float = 0.02
```

实现位置：`models/fr_quad/src/fr_quad/components/rotor.py:61`

<a id="motorconfig-cmd_min"></a>

#### `cmd_min`

```python
cmd_min: float = -1.0
```

实现位置：`models/fr_quad/src/fr_quad/components/rotor.py:62`

<a id="motorconfig-cmd_max"></a>

#### `cmd_max`

```python
cmd_max: float = 1.0
```

实现位置：`models/fr_quad/src/fr_quad/components/rotor.py:63`

<a id="motorconfig-pwm_min"></a>

#### `pwm_min`

```python
pwm_min: float = 1000.0
```

实现位置：`models/fr_quad/src/fr_quad/components/rotor.py:64`

<a id="motorconfig-pwm_max"></a>

#### `pwm_max`

```python
pwm_max: float = 2000.0
```

实现位置：`models/fr_quad/src/fr_quad/components/rotor.py:65`

<a id="motorconfig-pwm_saturation_min"></a>

#### `pwm_saturation_min`

```python
pwm_saturation_min: float = 0.0
```

实现位置：`models/fr_quad/src/fr_quad/components/rotor.py:66`

<a id="motorconfig-pwm_saturation_max"></a>

#### `pwm_saturation_max`

```python
pwm_saturation_max: float = 2400.0
```

实现位置：`models/fr_quad/src/fr_quad/components/rotor.py:67`

<a id="motorconfig-validate_motor"></a>

#### `validate_motor`

```python
def validate_motor() -> MotorConfig
```

校验标定轴、时间常数与三个映射区间。

**返回**

| 类型                     | 说明                     |
| ------------------------ | ------------------------ |
| <code>MotorConfig</code> | 通过局部物理校验的配置。 |

**异常**

| 类型                    | 说明                             |
| ----------------------- | -------------------------------- |
| <code>ValueError</code> | 标定轴、时间常数或映射区间无效。 |

实现位置：`models/fr_quad/src/fr_quad/components/rotor.py:69`

实现位置：`models/fr_quad/src/fr_quad/components/rotor.py:18`

<a id="rotorloadsconfig"></a>

### `RotorLoadsConfig`

```python
class RotorLoadsConfig(BaseModel)
```

旋翼标定、X 型安装几何、阻力与载荷不确定度。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>model_config</code> | — | 冻结局部结构并拒绝未知字段的 Pydantic 校验策略。 |
| <code>rpm_to_thrust_breakpoints</code> | <code>tuple[float, ...]</code> | 严格递增 RPM 轴，至少两个有限点。 |
| <code>rpm_to_thrust_table</code> | <code>tuple[float, ...]</code> | 同长度单旋翼推力表，N。 |
| <code>thrust_saturation_max</code> | <code>float</code> | 标称单旋翼推力上限，N。 |
| <code>arm_length</code> | <code>float</code> | 重心到旋翼水平距离，m。 |
| <code>rpm_to_rads_gain</code> | <code>float</code> | RPM 到 rad/s 的正换算系数。 |
| <code>z_torque_coefficient</code> | <code>float</code> | 非负二次反扭矩系数，N*m/(rad/s)^2。 |
| <code>motor_directions</code> | <code>tuple[float, ...]</code> | FR/RL/FL/RR 对机体 +Z 的四个 ±1 扭矩符号。 |
| <code>drag_coefficient</code> | <code>float</code> | 非负等效二次阻力系数，kg/m。 |
| <code>drag_speed_epsilon</code> | <code>float</code> | 正的阻力导数正则化速度，m/s。 |
| <code>relative_limit</code> | <code>float</code> | 逐旋翼推力/扭矩与逐轴阻力相对扰动上界。 |

<a id="rotorloadsconfig-model_config"></a>

#### `model_config`

```python
model_config = ConfigDict(frozen=True, extra='forbid', allow_inf_nan=False, validate_default=True)
```

实现位置：`models/fr_quad/src/fr_quad/components/rotor.py:114`

<a id="rotorloadsconfig-rpm_to_thrust_breakpoints"></a>

#### `rpm_to_thrust_breakpoints`

```python
rpm_to_thrust_breakpoints: tuple[float, ...] = (2847.0, 3689.0, 4585.0, 5400.0, 6400.0, 7000.0, 7800.0, 8222.0, 9300.0, 10700.0)
```

实现位置：`models/fr_quad/src/fr_quad/components/rotor.py:117`

<a id="rotorloadsconfig-rpm_to_thrust_table"></a>

#### `rpm_to_thrust_table`

```python
rpm_to_thrust_table: tuple[float, ...] = (0.6664, 1.4308, 2.3422, 3.3418, 4.9098, 5.929, 7.399, 7.6244, 10.976, 13.72)
```

实现位置：`models/fr_quad/src/fr_quad/components/rotor.py:129`

<a id="rotorloadsconfig-thrust_saturation_max"></a>

#### `thrust_saturation_max`

```python
thrust_saturation_max: float = 13.72
```

实现位置：`models/fr_quad/src/fr_quad/components/rotor.py:141`

<a id="rotorloadsconfig-arm_length"></a>

#### `arm_length`

```python
arm_length: float = 0.205
```

实现位置：`models/fr_quad/src/fr_quad/components/rotor.py:142`

<a id="rotorloadsconfig-rpm_to_rads_gain"></a>

#### `rpm_to_rads_gain`

```python
rpm_to_rads_gain: float = 0.10471975511966
```

实现位置：`models/fr_quad/src/fr_quad/components/rotor.py:143`

<a id="rotorloadsconfig-z_torque_coefficient"></a>

#### `z_torque_coefficient`

```python
z_torque_coefficient: float = 1.779e-07
```

实现位置：`models/fr_quad/src/fr_quad/components/rotor.py:144`

<a id="rotorloadsconfig-motor_directions"></a>

#### `motor_directions`

```python
motor_directions: tuple[float, ...] = (1.0, 1.0, -1.0, -1.0)
```

实现位置：`models/fr_quad/src/fr_quad/components/rotor.py:145`

<a id="rotorloadsconfig-drag_coefficient"></a>

#### `drag_coefficient`

```python
drag_coefficient: float = 0.073
```

实现位置：`models/fr_quad/src/fr_quad/components/rotor.py:146`

<a id="rotorloadsconfig-drag_speed_epsilon"></a>

#### `drag_speed_epsilon`

```python
drag_speed_epsilon: float = 0.001
```

实现位置：`models/fr_quad/src/fr_quad/components/rotor.py:147`

<a id="rotorloadsconfig-relative_limit"></a>

#### `relative_limit`

```python
relative_limit: float = 0.5
```

实现位置：`models/fr_quad/src/fr_quad/components/rotor.py:149`

<a id="rotorloadsconfig-validate_loads"></a>

#### `validate_loads`

```python
def validate_loads() -> RotorLoadsConfig
```

校验推力标定、安装几何、旋向与载荷尺度。

**返回**

| 类型                          | 说明                     |
| ----------------------------- | ------------------------ |
| <code>RotorLoadsConfig</code> | 通过局部物理校验的配置。 |

**异常**

| 类型                    | 说明                                 |
| ----------------------- | ------------------------------------ |
| <code>ValueError</code> | 推力标定、几何、旋向或载荷尺度无效。 |

实现位置：`models/fr_quad/src/fr_quad/components/rotor.py:151`

实现位置：`models/fr_quad/src/fr_quad/components/rotor.py:97`

<a id="quadrotormotor"></a>

### `QuadRotorMotor`

```python
def QuadRotorMotor(cfg: MotorConfig = _DEFAULT_MOTOR) -> None
```

把归一化指令映射为 RPM 并施加一阶电机动力学。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>MotorConfig</code> | <code>_DEFAULT_MOTOR</code> | 局部配置，提供指令与 PWM 区间、PWM 到 RPM 标定表和电机时间常数。 |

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

实现位置：`models/fr_quad/src/fr_quad/components/rotor.py:187`

<a id="quadrotoraerodynamics"></a>

### `QuadRotorAerodynamics`

```python
def QuadRotorAerodynamics(cfg: RotorLoadsConfig = _DEFAULT_LOADS) -> None
```

由旋翼转速与相对气流速度计算 FRD 力与力矩。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>RotorLoadsConfig</code> | <code>_DEFAULT_LOADS</code> | 局部配置，提供 RPM 到推力标定表、力臂、反扭矩系数、旋向与阻力系数。 |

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

实现位置：`models/fr_quad/src/fr_quad/components/rotor.py:253`
