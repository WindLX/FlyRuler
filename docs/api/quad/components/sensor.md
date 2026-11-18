# fr_quad.components.sensor

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

外部驱动噪声的确定性 19 通道观测向量。

## 公开成员

| 名称                                      | 类型 | 定义位置 |
| ----------------------------------------- | ---- | -------- |
| [`SensorNoiseConfig`](#sensornoiseconfig) | 类   | 本页     |
| [`QuadSensor`](#quadsensor)               | 函数 | 本页     |

## 定义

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
| <code>model_config</code> | — | 冻结局部结构并拒绝未知字段的 Pydantic 校验策略。 |
| <code>position_std</code> | <code>tuple[float, ...]</code> | NED 位置 1σ，<code>(3,)</code>，m，逐元素非负，默认 <code>[0.05, 0.05, 0.10]</code>。 |
| <code>velocity_std</code> | <code>tuple[float, ...]</code> | NED 速度 1σ，<code>(3,)</code>，m/s，逐元素非负，默认 <code>[0.02] * 3</code>。 |
| <code>euler_std</code> | <code>tuple[float, ...]</code> | FRD 欧拉角 1σ，<code>(3,)</code>，rad，逐元素非负，默认 <code>[0.002] * 3</code>。 |
| <code>gyro_std</code> | <code>tuple[float, ...]</code> | FRD 机体角速度 1σ，<code>(3,)</code>，rad/s，逐元素非负，默认 <code>[0.001] * 3</code>。 |
| <code>specific_force_std</code> | <code>tuple[float, ...]</code> | FRD 比力 1σ，<code>(3,)</code>，m/s^2，逐元素非负，默认 <code>[0.02] * 3</code>。 |
| <code>rpm_std</code> | <code>tuple[float, ...]</code> | 四个旋翼转速 1σ，<code>(4,)</code>，rpm，逐元素非负，默认 <code>[5.0] * 4</code>。 |

<a id="sensornoiseconfig-model_config"></a>

#### `model_config`

```python
model_config = ConfigDict(frozen=True, extra='forbid', allow_inf_nan=False, validate_default=True)
```

实现位置：`models/fr_quad/src/fr_quad/components/sensor.py:35`

<a id="sensornoiseconfig-position_std"></a>

#### `position_std`

```python
position_std: tuple[float, ...] = (0.05, 0.05, 0.1)
```

实现位置：`models/fr_quad/src/fr_quad/components/sensor.py:39`

<a id="sensornoiseconfig-velocity_std"></a>

#### `velocity_std`

```python
velocity_std: tuple[float, ...] = (0.02,) * 3
```

实现位置：`models/fr_quad/src/fr_quad/components/sensor.py:40`

<a id="sensornoiseconfig-euler_std"></a>

#### `euler_std`

```python
euler_std: tuple[float, ...] = (0.002,) * 3
```

实现位置：`models/fr_quad/src/fr_quad/components/sensor.py:41`

<a id="sensornoiseconfig-gyro_std"></a>

#### `gyro_std`

```python
gyro_std: tuple[float, ...] = (0.001,) * 3
```

实现位置：`models/fr_quad/src/fr_quad/components/sensor.py:42`

<a id="sensornoiseconfig-specific_force_std"></a>

#### `specific_force_std`

```python
specific_force_std: tuple[float, ...] = (0.02,) * 3
```

实现位置：`models/fr_quad/src/fr_quad/components/sensor.py:43`

<a id="sensornoiseconfig-rpm_std"></a>

#### `rpm_std`

```python
rpm_std: tuple[float, ...] = (5.0,) * 4
```

实现位置：`models/fr_quad/src/fr_quad/components/sensor.py:44`

<a id="sensornoiseconfig-validate_vector3_std"></a>

#### `validate_vector3_std`

```python
def validate_vector3_std(value: tuple[float, ...]) -> tuple[float, ...]
```

校验三维标准差向量由 3 个有限的非负值组成。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>value</code> | <code>tuple[float, ...]</code> | <code>—</code> | 待校验的标准差 tuple。 |

**返回**

| 类型                           | 说明                 |
| ------------------------------ | -------------------- |
| <code>tuple[float, ...]</code> | 通过校验的原 tuple。 |

**异常**

| 类型                    | 说明                               |
| ----------------------- | ---------------------------------- |
| <code>ValueError</code> | 长度不为 3，或存在非有限值、负值。 |

实现位置：`models/fr_quad/src/fr_quad/components/sensor.py:46`

<a id="sensornoiseconfig-validate_rpm_std"></a>

#### `validate_rpm_std`

```python
def validate_rpm_std(value: tuple[float, ...]) -> tuple[float, ...]
```

校验四个旋翼转速的标准差向量由 4 个有限的非负值组成。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>value</code> | <code>tuple[float, ...]</code> | <code>—</code> | 待校验的标准差 tuple。 |

**返回**

| 类型                           | 说明                 |
| ------------------------------ | -------------------- |
| <code>tuple[float, ...]</code> | 通过校验的原 tuple。 |

**异常**

| 类型                    | 说明                               |
| ----------------------- | ---------------------------------- |
| <code>ValueError</code> | 长度不为 4，或存在非有限值、负值。 |

实现位置：`models/fr_quad/src/fr_quad/components/sensor.py:75`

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

实现位置：`models/fr_quad/src/fr_quad/components/sensor.py:96`

实现位置：`models/fr_quad/src/fr_quad/components/sensor.py:15`

<a id="quadsensor"></a>

### `QuadSensor`

```python
def QuadSensor(cfg: SensorNoiseConfig) -> None
```

返回干净真值与叠加按标准差缩放的标准化噪声后的测量值。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>SensorNoiseConfig</code> | <code>—</code> | 传感器噪声配置，提供 19 个通道各自的 1σ 标准差。 |

> [!NOTE]
>
> 输入端口：`position` 为 `(3,)` m，`velocity` 为 `(3,)` m/s，`euler` 为 `(3,)` rad，`gyro` 为 `(3,)` rad/s，`specific_force` 为 `(3,)` m/s^2， `rpm` 为 `(4,)` rpm（固定旋翼顺序），`noise` 为 `(19,)` 标准化样本。
>
> 若希望按高斯解释，`noise` 应传入零均值、单位方差样本，全部取零则观测完全确定。采样率、相关性、零偏与随机种子都由调用方负责，该块不保存隐藏状态。
>
> 输出端口 `clean_y` 与 `measurement` 均为 `(19,)`，通道顺序为 NED 位置 `0:3`（m）、NED 速度 `3:6`（m/s）、FRD 欧拉角 `6:9`（rad）、FRD 机体角速度 `9:12`（rad/s）、FRD 比力 `12:15`（m/s^2）和四个旋翼转速 `15:19`（rpm，固定旋翼顺序）。

实现位置：`models/fr_quad/src/fr_quad/components/sensor.py:114`
