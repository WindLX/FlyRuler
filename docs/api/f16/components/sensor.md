# fr_f16.components.sensor

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

确定性的 23 通道传感器与局部噪声配置。

## 公开成员

| 名称                                            | 类型 | 定义位置 |
| ----------------------------------------------- | ---- | -------- |
| [`F16SensorNoiseConfig`](#f16sensornoiseconfig) | 类   | 本页     |
| [`F16Sensor`](#f16sensor)                       | 函数 | 本页     |

## 定义

<a id="f16sensornoiseconfig"></a>

### `F16SensorNoiseConfig`

```python
class F16SensorNoiseConfig(BaseModel)
```

固定 23 通道传感器向量的一倍标准差尺度。

模型计算 `measurement = truth + std * sample`，内部从不生成随机数。位置/速度使用 NED；欧拉角、陀螺和比力遵循 FRD 约定。控制量顺序为推力、升降舵、副翼和方向舵，混合单位 `[N, rad, rad, rad]`。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>position_std</code> | <code>tuple[float, ...]</code> | NED 位置标准差 <code>[m]</code>，3 元非负。 |
| <code>velocity_std</code> | <code>tuple[float, ...]</code> | NED 速度标准差 <code>[m/s]</code>，3 元非负。 |
| <code>euler_std</code> | <code>tuple[float, ...]</code> | 欧拉角标准差 <code>[rad]</code>，3 元非负。 |
| <code>gyro_std</code> | <code>tuple[float, ...]</code> | 陀螺标准差 <code>[rad/s]</code>，3 元非负。 |
| <code>specific_force_std</code> | <code>tuple[float, ...]</code> | 比力标准差 <code>[m/s^2]</code>，3 元非负。 |
| <code>alpha_std</code> | <code>float</code> | 迎角标准差 <code>[rad]</code>，非负。 |
| <code>beta_std</code> | <code>float</code> | 侧滑角标准差 <code>[rad]</code>，非负。 |
| <code>tas_std</code> | <code>float</code> | 真空速标准差 <code>[m/s]</code>，非负。 |
| <code>qbar_std</code> | <code>float</code> | 动压标准差 <code>[Pa]</code>，非负。 |
| <code>control_std</code> | <code>tuple[float, ...]</code> | 控制量标准差 <code>[N, rad, rad, rad]</code>，4 元非负。 |

<a id="f16sensornoiseconfig-model_config"></a>

#### `model_config`

```python
model_config = ConfigDict(frozen=True, extra='forbid', allow_inf_nan=False)
```

冻结噪声尺度，不在模型内随机采样。

实现位置：`models/fr_f16/src/fr_f16/components/sensor.py:35`

<a id="f16sensornoiseconfig-position_std"></a>

#### `position_std`

```python
position_std: tuple[float, ...] = (0.05, 0.05, 0.1)
```

实现位置：`models/fr_f16/src/fr_f16/components/sensor.py:37`

<a id="f16sensornoiseconfig-velocity_std"></a>

#### `velocity_std`

```python
velocity_std: tuple[float, ...] = (0.02,) * 3
```

实现位置：`models/fr_f16/src/fr_f16/components/sensor.py:38`

<a id="f16sensornoiseconfig-euler_std"></a>

#### `euler_std`

```python
euler_std: tuple[float, ...] = (0.002,) * 3
```

实现位置：`models/fr_f16/src/fr_f16/components/sensor.py:39`

<a id="f16sensornoiseconfig-gyro_std"></a>

#### `gyro_std`

```python
gyro_std: tuple[float, ...] = (0.001,) * 3
```

实现位置：`models/fr_f16/src/fr_f16/components/sensor.py:40`

<a id="f16sensornoiseconfig-specific_force_std"></a>

#### `specific_force_std`

```python
specific_force_std: tuple[float, ...] = (0.02,) * 3
```

实现位置：`models/fr_f16/src/fr_f16/components/sensor.py:41`

<a id="f16sensornoiseconfig-alpha_std"></a>

#### `alpha_std`

```python
alpha_std: float = float(np.deg2rad(0.125))
```

实现位置：`models/fr_f16/src/fr_f16/components/sensor.py:42`

<a id="f16sensornoiseconfig-beta_std"></a>

#### `beta_std`

```python
beta_std: float = float(np.deg2rad(0.125))
```

实现位置：`models/fr_f16/src/fr_f16/components/sensor.py:43`

<a id="f16sensornoiseconfig-tas_std"></a>

#### `tas_std`

```python
tas_std: float = 0.5
```

实现位置：`models/fr_f16/src/fr_f16/components/sensor.py:44`

<a id="f16sensornoiseconfig-qbar_std"></a>

#### `qbar_std`

```python
qbar_std: float = Pressure.psi_to_pa(0.00028)
```

实现位置：`models/fr_f16/src/fr_f16/components/sensor.py:45`

<a id="f16sensornoiseconfig-control_std"></a>

#### `control_std`

```python
control_std: tuple[float, ...] = (0.0, *(float(np.deg2rad(0.01)),) * 3)
```

实现位置：`models/fr_f16/src/fr_f16/components/sensor.py:46`

<a id="f16sensornoiseconfig-validate_vector3_std"></a>

#### `validate_vector3_std`

```python
def validate_vector3_std(value: tuple[float, ...]) -> tuple[float, ...]
```

校验三元传感器标准差为有限非负值。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>value</code> | <code>tuple[float, ...]</code> | <code>—</code> | 待校验的 3 元标准差列表。 |

**返回**

| 类型                           | 说明                       |
| ------------------------------ | -------------------------- |
| <code>tuple[float, ...]</code> | 校验通过时原样返回该列表。 |

**异常**

| 类型                    | 说明                               |
| ----------------------- | ---------------------------------- |
| <code>ValueError</code> | 长度不是 3，或存在非有限值或负值。 |

实现位置：`models/fr_f16/src/fr_f16/components/sensor.py:48`

<a id="f16sensornoiseconfig-validate_control_std"></a>

#### `validate_control_std`

```python
def validate_control_std(value: tuple[float, ...]) -> tuple[float, ...]
```

校验四元控制标准差为有限非负值。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>value</code> | <code>tuple[float, ...]</code> | <code>—</code> | 待校验的 4 元标准差列表。 |

**返回**

| 类型                           | 说明                       |
| ------------------------------ | -------------------------- |
| <code>tuple[float, ...]</code> | 校验通过时原样返回该列表。 |

**异常**

| 类型                    | 说明                               |
| ----------------------- | ---------------------------------- |
| <code>ValueError</code> | 长度不是 4，或存在非有限值或负值。 |

实现位置：`models/fr_f16/src/fr_f16/components/sensor.py:77`

<a id="f16sensornoiseconfig-flat_std"></a>

#### `flat_std`

```python
def flat_std() -> list[float]
```

按公开的 23 通道 `clean_y/y` 顺序返回尺度。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>list[float]</code> | 位置、速度、欧拉角、陀螺、比力、迎角、侧滑角、TAS、动压与控制的 |
| <code>list[float]</code> | 23 元拼接列表。 |

实现位置：`models/fr_f16/src/fr_f16/components/sensor.py:97`

实现位置：`models/fr_f16/src/fr_f16/components/sensor.py:15`

<a id="f16sensor"></a>

### `F16Sensor`

```python
def F16Sensor(cfg: F16SensorNoiseConfig) -> None
```

组装真值并叠加外部提供的标准化噪声。

通道顺序为位置、NED 速度、欧拉角、陀螺、比力、迎角、侧滑角、TAS、动压和实际控制量。采样、随机种子、零偏与相关性由调用方负责，不隐藏为模型状态。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>F16SensorNoiseConfig</code> | <code>—</code> | 23 通道一倍标准差尺度配置。 |

实现位置：`models/fr_f16/src/fr_f16/components/sensor.py:119`
