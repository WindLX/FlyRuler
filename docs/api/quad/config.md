# fr_quad.config

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

fr_quad 的校验配置模型与 TOML 加载器。

除显式标注为 RPM/PWM 的量外，所有物理量使用 SI 单位；坐标类设置遵循 NED 世界轴与 FRD 机体轴。TOML 文件仍是可人工编辑的事实源，这些 Pydantic 模型只为程序化使用提供默认值，并拒绝结构非法的配置。

## 公开成员

| 名称                                      | 类型 | 定义位置 |
| ----------------------------------------- | ---- | -------- |
| [`QuadRotorConfig`](#quadrotorconfig)     | 类   | 本页     |
| [`SensorNoiseConfig`](#sensornoiseconfig) | 类   | 本页     |
| [`UncertaintyConfig`](#uncertaintyconfig) | 类   | 本页     |
| [`load_config`](#load_config)             | 函数 | 本页     |

## 定义

<a id="quadrotorconfig"></a>

### `QuadRotorConfig`

```python
class QuadRotorConfig(BaseModel)
```

完整的标称机体、动力与环境配置。

旋翼索引数组一律使用 `[右前, 左后, 左前, 右后]` 顺序；模型为 FRD 轴下的 X 型四旋翼。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>pwm_to_rpm_breakpoints</code> | <code>list[float]</code> | PWM 到 RPM 标定表断点，<code>(10,)</code>，微秒级 PWM，升序。 |
| <code>pwm_to_rpm_table</code> | <code>list[float]</code> | PWM 到 RPM 标定表取值，<code>(10,)</code>，rpm。 |
| <code>rpm_to_thrust_breakpoints</code> | <code>list[float]</code> | RPM 到推力标定表断点，<code>(10,)</code>，rpm，升序。 |
| <code>rpm_to_thrust_table</code> | <code>list[float]</code> | RPM 到推力标定表取值，<code>(10,)</code>，N。 |
| <code>motor_time_constant</code> | <code>float</code> | 一阶电机时间常数，s，默认 0.02。 |
| <code>initial_rpm</code> | <code>float</code> | 默认初始转速，rpm，默认 5271.2117152035735。 |
| <code>cmd_min</code> | <code>float</code> | 归一化指令下界，无量纲，默认 -1.0。 |
| <code>cmd_max</code> | <code>float</code> | 归一化指令上界，无量纲，默认 1.0。 |
| <code>pwm_min</code> | <code>float</code> | 指令下界对应的名义 PWM，默认 1000.0。 |
| <code>pwm_max</code> | <code>float</code> | 指令上界对应的名义 PWM，默认 2000.0。 |
| <code>pwm_saturation_min</code> | <code>float</code> | PWM 外推区间下界，默认 0.0。 |
| <code>pwm_saturation_max</code> | <code>float</code> | PWM 外推区间上界，默认 2400.0。 |
| <code>thrust_saturation_max</code> | <code>float</code> | 单旋翼标称推力上限，N，默认 13.72。 |
| <code>arm_length</code> | <code>float</code> | 重心到旋翼的水平距离，m，默认 0.205。 |
| <code>rpm_to_rads_gain</code> | <code>float</code> | RPM 到 rad/s 的换算增益 <code>2*pi/60</code>，默认 0.104719755119660。 |
| <code>z_torque_coefficient</code> | <code>float</code> | 反扭矩系数 <code>k_Q</code>，N*m/(rad/s)^2，默认 1.779e-07。 |
| <code>motor_directions</code> | <code>list[float]</code> | 四个旋翼反扭矩在机体 <code>+Z</code> 上的符号，默认 <code>[1.0, 1.0, -1.0, -1.0]</code>。 |
| <code>drag_coefficient</code> | <code>float</code> | 等效轴向阻力系数，kg/m，默认 0.073。 |
| <code>drag_speed_epsilon</code> | <code>float</code> | 二次阻力导数的正则化速度尺度，m/s，必须大于 0， 默认 1.0e-3。 |
| <code>mass</code> | <code>float</code> | 标称刚体质量，kg，默认 1.612868879。 |
| <code>inertia</code> | <code>list[list[float]]</code> | FRD 重心惯量张量，<code>(3, 3)</code>，kg*m^2，必须对称且正定。 |
| <code>inertia_inv</code> | <code>list[list[float]]</code> | 逆惯量张量，<code>(3, 3)</code>，1/(kg*m^2)；留空时由 <code>model_post_init</code> 自动求逆。 |
| <code>ground</code> | <code>GroundContactConfig</code> | 四点地面接触配置，默认见 <code>_default_ground_config</code>。 |
| <code>uncertainty</code> | <code>UncertaintyConfig</code> | 运行时参数扰动上界。 |
| <code>sensor_noise</code> | <code>SensorNoiseConfig</code> | 19 通道传感器噪声 1σ 缩放。 |

<a id="quadrotorconfig-pwm_to_rpm_breakpoints"></a>

#### `pwm_to_rpm_breakpoints`

```python
pwm_to_rpm_breakpoints: list[float] = [1301.0, 1347.0, 1402.0, 1459.0, 1522.0, 1591.0, 1661.0, 1702.0, 1778.0, 1932.0]
```

实现位置：`models/fr_quad/src/fr_quad/config.py:199`

<a id="quadrotorconfig-pwm_to_rpm_table"></a>

#### `pwm_to_rpm_table`

```python
pwm_to_rpm_table: list[float] = [2847.0, 3689.0, 4585.0, 5400.0, 6400.0, 7000.0, 7800.0, 8222.0, 9300.0, 10700.0]
```

实现位置：`models/fr_quad/src/fr_quad/config.py:213`

<a id="quadrotorconfig-rpm_to_thrust_breakpoints"></a>

#### `rpm_to_thrust_breakpoints`

```python
rpm_to_thrust_breakpoints: list[float] = [2847.0, 3689.0, 4585.0, 5400.0, 6400.0, 7000.0, 7800.0, 8222.0, 9300.0, 10700.0]
```

实现位置：`models/fr_quad/src/fr_quad/config.py:227`

<a id="quadrotorconfig-rpm_to_thrust_table"></a>

#### `rpm_to_thrust_table`

```python
rpm_to_thrust_table: list[float] = [0.6664, 1.4308, 2.3422, 3.3418, 4.9098, 5.929, 7.399, 7.6244, 10.976, 13.72]
```

实现位置：`models/fr_quad/src/fr_quad/config.py:241`

<a id="quadrotorconfig-motor_time_constant"></a>

#### `motor_time_constant`

```python
motor_time_constant: float = 0.02
```

实现位置：`models/fr_quad/src/fr_quad/config.py:256`

<a id="quadrotorconfig-initial_rpm"></a>

#### `initial_rpm`

```python
initial_rpm: float = 5271.2117152035735
```

实现位置：`models/fr_quad/src/fr_quad/config.py:257`

<a id="quadrotorconfig-cmd_min"></a>

#### `cmd_min`

```python
cmd_min: float = -1.0
```

实现位置：`models/fr_quad/src/fr_quad/config.py:259`

<a id="quadrotorconfig-cmd_max"></a>

#### `cmd_max`

```python
cmd_max: float = 1.0
```

实现位置：`models/fr_quad/src/fr_quad/config.py:260`

<a id="quadrotorconfig-pwm_min"></a>

#### `pwm_min`

```python
pwm_min: float = 1000.0
```

实现位置：`models/fr_quad/src/fr_quad/config.py:261`

<a id="quadrotorconfig-pwm_max"></a>

#### `pwm_max`

```python
pwm_max: float = 2000.0
```

实现位置：`models/fr_quad/src/fr_quad/config.py:262`

<a id="quadrotorconfig-pwm_saturation_min"></a>

#### `pwm_saturation_min`

```python
pwm_saturation_min: float = 0.0
```

实现位置：`models/fr_quad/src/fr_quad/config.py:266`

<a id="quadrotorconfig-pwm_saturation_max"></a>

#### `pwm_saturation_max`

```python
pwm_saturation_max: float = 2400.0
```

实现位置：`models/fr_quad/src/fr_quad/config.py:267`

<a id="quadrotorconfig-thrust_saturation_max"></a>

#### `thrust_saturation_max`

```python
thrust_saturation_max: float = 13.72
```

实现位置：`models/fr_quad/src/fr_quad/config.py:269`

<a id="quadrotorconfig-arm_length"></a>

#### `arm_length`

```python
arm_length: float = 0.205
```

实现位置：`models/fr_quad/src/fr_quad/config.py:271`

<a id="quadrotorconfig-rpm_to_rads_gain"></a>

#### `rpm_to_rads_gain`

```python
rpm_to_rads_gain: float = 0.10471975511966
```

实现位置：`models/fr_quad/src/fr_quad/config.py:273`

<a id="quadrotorconfig-z_torque_coefficient"></a>

#### `z_torque_coefficient`

```python
z_torque_coefficient: float = 1.779e-07
```

实现位置：`models/fr_quad/src/fr_quad/config.py:275`

<a id="quadrotorconfig-motor_directions"></a>

#### `motor_directions`

```python
motor_directions: list[float] = [1.0, 1.0, -1.0, -1.0]
```

实现位置：`models/fr_quad/src/fr_quad/config.py:278`

<a id="quadrotorconfig-drag_coefficient"></a>

#### `drag_coefficient`

```python
drag_coefficient: float = 0.073
```

实现位置：`models/fr_quad/src/fr_quad/config.py:282`

<a id="quadrotorconfig-drag_speed_epsilon"></a>

#### `drag_speed_epsilon`

```python
drag_speed_epsilon: float = 0.001
```

实现位置：`models/fr_quad/src/fr_quad/config.py:284`

<a id="quadrotorconfig-mass"></a>

#### `mass`

```python
mass: float = 1.612868879
```

实现位置：`models/fr_quad/src/fr_quad/config.py:287`

<a id="quadrotorconfig-inertia"></a>

#### `inertia`

```python
inertia: list[list[float]] = [[0.00937366, -0.00011772, 7.083e-05], [-0.00011772, 0.01175506, -0.00011032], [7.083e-05, -0.00011032, 0.01753355]]
```

实现位置：`models/fr_quad/src/fr_quad/config.py:288`

<a id="quadrotorconfig-inertia_inv"></a>

#### `inertia_inv`

```python
inertia_inv: list[list[float]] = []
```

实现位置：`models/fr_quad/src/fr_quad/config.py:295`

<a id="quadrotorconfig-ground"></a>

#### `ground`

```python
ground: GroundContactConfig = _default_ground_config()
```

实现位置：`models/fr_quad/src/fr_quad/config.py:296`

<a id="quadrotorconfig-uncertainty"></a>

#### `uncertainty`

```python
uncertainty: UncertaintyConfig = UncertaintyConfig()
```

实现位置：`models/fr_quad/src/fr_quad/config.py:297`

<a id="quadrotorconfig-sensor_noise"></a>

#### `sensor_noise`

```python
sensor_noise: SensorNoiseConfig = SensorNoiseConfig()
```

实现位置：`models/fr_quad/src/fr_quad/config.py:298`

<a id="quadrotorconfig-model_post_init"></a>

#### `model_post_init`

```python
def model_post_init(__context: object) -> None
```

校验模型计算依赖的不变量，并在未显式给出时推导逆惯量。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>&#95;&#95;context</code> | <code>object</code> | <code>—</code> | Pydantic 传入的模型上下文，本实现不使用。 |

**异常**

| 类型                    | 说明                                               |
| ----------------------- | -------------------------------------------------- |
| <code>ValueError</code> | 标定、执行器、机体参数或惯量不满足模型约束时抛出。 |

实现位置：`models/fr_quad/src/fr_quad/config.py:300`

实现位置：`models/fr_quad/src/fr_quad/config.py:159`

<a id="sensornoiseconfig"></a>

### `SensorNoiseConfig`

```python
class SensorNoiseConfig(BaseModel)
```

外部 19 通道噪声向量的 1σ 缩放系数。

模型自身不生成随机值，而是接收标准化样本并按 `measurement = truth + std * sample` 计算测量值。位置与速度位于 NED，欧拉角、陀螺与比力遵循 FRD 约定。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>position_std</code> | <code>list[float]</code> | NED 位置 1σ，<code>(3,)</code>，m，逐元素非负，默认 <code>[0.05, 0.05, 0.10]</code>。 |
| <code>velocity_std</code> | <code>list[float]</code> | NED 速度 1σ，<code>(3,)</code>，m/s，逐元素非负，默认 <code>[0.02] * 3</code>。 |
| <code>euler_std</code> | <code>list[float]</code> | FRD 欧拉角 1σ，<code>(3,)</code>，rad，逐元素非负，默认 <code>[0.002] * 3</code>。 |
| <code>gyro_std</code> | <code>list[float]</code> | FRD 机体角速度 1σ，<code>(3,)</code>，rad/s，逐元素非负，默认 <code>[0.001] * 3</code>。 |
| <code>specific_force_std</code> | <code>list[float]</code> | FRD 比力 1σ，<code>(3,)</code>，m/s^2，逐元素非负，默认 <code>[0.02] * 3</code>。 |
| <code>rpm_std</code> | <code>list[float]</code> | 四个旋翼转速 1σ，<code>(4,)</code>，rpm，逐元素非负，默认 <code>[5.0] * 4</code>。 |

<a id="sensornoiseconfig-position_std"></a>

#### `position_std`

```python
position_std: list[float] = [0.05, 0.05, 0.1]
```

实现位置：`models/fr_quad/src/fr_quad/config.py:84`

<a id="sensornoiseconfig-velocity_std"></a>

#### `velocity_std`

```python
velocity_std: list[float] = [0.02] * 3
```

实现位置：`models/fr_quad/src/fr_quad/config.py:85`

<a id="sensornoiseconfig-euler_std"></a>

#### `euler_std`

```python
euler_std: list[float] = [0.002] * 3
```

实现位置：`models/fr_quad/src/fr_quad/config.py:86`

<a id="sensornoiseconfig-gyro_std"></a>

#### `gyro_std`

```python
gyro_std: list[float] = [0.001] * 3
```

实现位置：`models/fr_quad/src/fr_quad/config.py:87`

<a id="sensornoiseconfig-specific_force_std"></a>

#### `specific_force_std`

```python
specific_force_std: list[float] = [0.02] * 3
```

实现位置：`models/fr_quad/src/fr_quad/config.py:88`

<a id="sensornoiseconfig-rpm_std"></a>

#### `rpm_std`

```python
rpm_std: list[float] = [5.0] * 4
```

实现位置：`models/fr_quad/src/fr_quad/config.py:89`

<a id="sensornoiseconfig-validate_vector3_std"></a>

#### `validate_vector3_std`

```python
def validate_vector3_std(value: list[float]) -> list[float]
```

校验三维标准差向量由 3 个有限的非负值组成。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>value</code> | <code>list[float]</code> | <code>—</code> | 待校验的标准差列表。 |

**返回**

| 类型                     | 说明               |
| ------------------------ | ------------------ |
| <code>list[float]</code> | 通过校验的原列表。 |

**异常**

| 类型                    | 说明                               |
| ----------------------- | ---------------------------------- |
| <code>ValueError</code> | 长度不为 3，或存在非有限值、负值。 |

实现位置：`models/fr_quad/src/fr_quad/config.py:91`

<a id="sensornoiseconfig-validate_rpm_std"></a>

#### `validate_rpm_std`

```python
def validate_rpm_std(value: list[float]) -> list[float]
```

校验四个旋翼转速的标准差向量由 4 个有限的非负值组成。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>value</code> | <code>list[float]</code> | <code>—</code> | 待校验的标准差列表。 |

**返回**

| 类型                     | 说明               |
| ------------------------ | ------------------ |
| <code>list[float]</code> | 通过校验的原列表。 |

**异常**

| 类型                    | 说明                               |
| ----------------------- | ---------------------------------- |
| <code>ValueError</code> | 长度不为 4，或存在非有限值、负值。 |

实现位置：`models/fr_quad/src/fr_quad/config.py:120`

<a id="sensornoiseconfig-flat_std"></a>

#### `flat_std`

```python
def flat_std() -> list[float]
```

按公开传感器向量顺序返回各通道标准差。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>list[float]</code> | <code>(19,)</code> 标准差列表，通道顺序为位置 <code>0:3</code>、速度 <code>3:6</code>、欧拉角 |
| <code>list[float]</code> | <code>6:9</code>、角速度 <code>9:12</code>、比力 <code>12:15</code> 和旋翼转速 <code>15:19</code>。 |

实现位置：`models/fr_quad/src/fr_quad/config.py:141`

实现位置：`models/fr_quad/src/fr_quad/config.py:65`

<a id="uncertaintyconfig"></a>

### `UncertaintyConfig`

```python
class UncertaintyConfig(BaseModel)
```

运行时无量纲参数扰动的统一上界。

扰动 `delta` 把标称值缩放为 `1 + delta`；实际参数端口由质量块与气动块声明。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>relative_limit</code> | <code>float</code> | 扰动绝对值上界，无量纲，取值 <code>(0, 0.5]</code>，默认 0.5。 |

<a id="uncertaintyconfig-relative_limit"></a>

#### `relative_limit`

```python
relative_limit: float = 0.5
```

实现位置：`models/fr_quad/src/fr_quad/config.py:62`

实现位置：`models/fr_quad/src/fr_quad/config.py:53`

<a id="load_config"></a>

### `load_config`

```python
def load_config(path: str | Path) -> QuadRotorConfig
```

加载并校验一个 fr_quad TOML 文件。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>path</code> | <code>str \| Path</code> | <code>—</code> | TOML 文件路径，可为 <code>str</code> 或 <code>Path</code>。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>QuadRotorConfig</code> | 校验后的 <code>QuadRotorConfig</code>；未显式提供逆惯量时已由配置中的惯量求逆。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>FileNotFoundError</code> | <code>path</code> 指向的文件不存在时由 <code>open</code> 抛出。 |
| <code>KeyError</code> | 缺少 <code>uav_model</code>/<code>fm_model</code> 必填小节或键时抛出。 |
| <code>ValueError</code> | 惯量形状、对称性或正定性校验失败时抛出。 |

> [!NOTE]
>
> 惯量可以是行主序的九个元素扁平数组，也可以是嵌套 `3x3` 数组，加载时统一整形为 FRD `3x3` 张量。`ground`、`uncertainty` 与 `sensor_noise` 小节可选，缺省时使用模型默认值；`uav_model` 与 `fm_model` 的必填键缺失会直接报错。

```python
from fr_quad import load_config

cfg = load_config("models/fr_quad/config.toml")
```

实现位置：`models/fr_quad/src/fr_quad/config.py:393`
