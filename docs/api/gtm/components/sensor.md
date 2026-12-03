# fr_gtm.components.sensor

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

由外部噪声驱动的 GTM 因果物理反馈。

## 公开成员

| 名称                                        | 类型 | 定义位置 |
| ------------------------------------------- | ---- | -------- |
| [`SensorConfig`](#sensorconfig)             | 类   | 本页     |
| [`SensorSingleConfig`](#sensorsingleconfig) | 类   | 本页     |
| [`Sensor`](#sensor)                         | 函数 | 本页     |

## 定义

<a id="sensorconfig"></a>

### `SensorConfig`

```python
class SensorConfig(BaseModel)
```

传感器输出向量的 GTM 传感器误差配置。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>gamma</code> | <code>SensorSingleConfig</code> | 航迹角通道误差，单位 deg。 |
| <code>alpha</code> | <code>SensorSingleConfig</code> | 迎角通道误差，单位 deg。 |
| <code>beta</code> | <code>SensorSingleConfig</code> | 侧滑角通道误差，单位 deg。 |
| <code>V</code> | <code>SensorSingleConfig</code> | 真空速通道误差，单位 m/s。 |
| <code>altitude</code> | <code>SensorSingleConfig</code> | 高度通道误差，单位 m。 |
| <code>phi</code> | <code>SensorSingleConfig</code> | 滚转角通道误差，单位 deg。 |
| <code>theta</code> | <code>SensorSingleConfig</code> | 俯仰角通道误差，单位 deg。 |
| <code>psi</code> | <code>SensorSingleConfig</code> | 偏航角通道误差，单位 deg。 |
| <code>p</code> | <code>SensorSingleConfig</code> | 滚转角速率通道误差，单位 deg/s。 |
| <code>q</code> | <code>SensorSingleConfig</code> | 俯仰角速率通道误差，单位 deg/s。 |
| <code>r</code> | <code>SensorSingleConfig</code> | 偏航角速率通道误差，单位 deg/s。 |
| <code>nz</code> | <code>SensorSingleConfig</code> | 法向过载通道误差，无量纲。 |
| <code>qbar</code> | <code>SensorSingleConfig</code> | 动压通道误差，单位 Pa。 |
| <code>elevator</code> | <code>SensorSingleConfig</code> | 升降舵位置通道误差，单位 deg。 |
| <code>aileron</code> | <code>SensorSingleConfig</code> | 副翼位置通道误差，单位 deg。 |
| <code>rudder</code> | <code>SensorSingleConfig</code> | 方向舵位置通道误差，单位 deg。 |
| <code>throttle</code> | <code>SensorSingleConfig</code> | 油门位置通道误差，无量纲。 |

> [!NOTE]
>
> 各通道误差按 `bias + scale * clean + noise * noise_std` 施加，其中 `noise` 是外部输入的标准化噪声。

<a id="sensorconfig-model_config"></a>

#### `model_config`

```python
model_config = ConfigDict(frozen=True)
```

传感器通道集合构造后不可替换。

实现位置：`models/fr_gtm/src/fr_gtm/components/sensor.py:59`

<a id="sensorconfig-gamma"></a>

#### `gamma`

```python
gamma: SensorSingleConfig = partial(SensorSingleConfig
```

实现位置：`models/fr_gtm/src/fr_gtm/components/sensor.py:62`

<a id="sensorconfig-alpha"></a>

#### `alpha`

```python
alpha: SensorSingleConfig = partial(SensorSingleConfig
```

实现位置：`models/fr_gtm/src/fr_gtm/components/sensor.py:65`

<a id="sensorconfig-beta"></a>

#### `beta`

```python
beta: SensorSingleConfig = partial(SensorSingleConfig
```

实现位置：`models/fr_gtm/src/fr_gtm/components/sensor.py:68`

<a id="sensorconfig-v"></a>

#### `V`

```python
V: SensorSingleConfig = partial(SensorSingleConfig
```

实现位置：`models/fr_gtm/src/fr_gtm/components/sensor.py:71`

<a id="sensorconfig-altitude"></a>

#### `altitude`

```python
altitude: SensorSingleConfig = partial(SensorSingleConfig
```

实现位置：`models/fr_gtm/src/fr_gtm/components/sensor.py:74`

<a id="sensorconfig-phi"></a>

#### `phi`

```python
phi: SensorSingleConfig = partial(SensorSingleConfig
```

实现位置：`models/fr_gtm/src/fr_gtm/components/sensor.py:77`

<a id="sensorconfig-theta"></a>

#### `theta`

```python
theta: SensorSingleConfig = partial(SensorSingleConfig
```

实现位置：`models/fr_gtm/src/fr_gtm/components/sensor.py:80`

<a id="sensorconfig-psi"></a>

#### `psi`

```python
psi: SensorSingleConfig = partial(SensorSingleConfig
```

实现位置：`models/fr_gtm/src/fr_gtm/components/sensor.py:83`

<a id="sensorconfig-p"></a>

#### `p`

```python
p: SensorSingleConfig = partial(SensorSingleConfig
```

实现位置：`models/fr_gtm/src/fr_gtm/components/sensor.py:86`

<a id="sensorconfig-q"></a>

#### `q`

```python
q: SensorSingleConfig = partial(SensorSingleConfig
```

实现位置：`models/fr_gtm/src/fr_gtm/components/sensor.py:89`

<a id="sensorconfig-r"></a>

#### `r`

```python
r: SensorSingleConfig = partial(SensorSingleConfig
```

实现位置：`models/fr_gtm/src/fr_gtm/components/sensor.py:92`

<a id="sensorconfig-nz"></a>

#### `nz`

```python
nz: SensorSingleConfig = partial(SensorSingleConfig
```

实现位置：`models/fr_gtm/src/fr_gtm/components/sensor.py:95`

<a id="sensorconfig-qbar"></a>

#### `qbar`

```python
qbar: SensorSingleConfig = partial(SensorSingleConfig
```

实现位置：`models/fr_gtm/src/fr_gtm/components/sensor.py:98`

<a id="sensorconfig-elevator"></a>

#### `elevator`

```python
elevator: SensorSingleConfig = partial(SensorSingleConfig
```

实现位置：`models/fr_gtm/src/fr_gtm/components/sensor.py:103`

<a id="sensorconfig-aileron"></a>

#### `aileron`

```python
aileron: SensorSingleConfig = partial(SensorSingleConfig
```

实现位置：`models/fr_gtm/src/fr_gtm/components/sensor.py:106`

<a id="sensorconfig-rudder"></a>

#### `rudder`

```python
rudder: SensorSingleConfig = partial(SensorSingleConfig
```

实现位置：`models/fr_gtm/src/fr_gtm/components/sensor.py:109`

<a id="sensorconfig-throttle"></a>

#### `throttle`

```python
throttle: SensorSingleConfig = partial(SensorSingleConfig
```

实现位置：`models/fr_gtm/src/fr_gtm/components/sensor.py:112`

<a id="sensorconfig-fullscale"></a>

#### `fullscale`

```python
def fullscale() -> SensorConfig
```

返回全尺寸传感器标定。

**返回**

| 类型                      | 说明                       |
| ------------------------- | -------------------------- |
| <code>SensorConfig</code> | 使用全尺寸默认误差的配置。 |

实现位置：`models/fr_gtm/src/fr_gtm/components/sensor.py:116`

<a id="sensorconfig-subscale"></a>

#### `subscale`

```python
def subscale() -> SensorConfig
```

返回缩比传感器标定。

**返回**

| 类型                      | 说明                     |
| ------------------------- | ------------------------ |
| <code>SensorConfig</code> | 使用缩比通道误差的配置。 |

实现位置：`models/fr_gtm/src/fr_gtm/components/sensor.py:125`

实现位置：`models/fr_gtm/src/fr_gtm/components/sensor.py:32`

<a id="sensorsingleconfig"></a>

### `SensorSingleConfig`

```python
class SensorSingleConfig(BaseModel)
```

单个传感器通道的偏置、比例与白噪声标准差。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>bias</code> | <code>float</code> | 加性偏置，单位与对应物理量一致。 |
| <code>scale</code> | <code>float</code> | 乘性比例系数。 |
| <code>noise_std</code> | <code>float</code> | 白噪声标准差，单位与对应物理量一致，必须非负。 |

> [!NOTE]
>
> `bias`、`scale` 与 `noise_std` 都必须是有限值。

<a id="sensorsingleconfig-bias"></a>

#### `bias`

```python
bias: float = 0.0
```

实现位置：`models/fr_gtm/src/fr_gtm/components/sensor.py:27`

<a id="sensorsingleconfig-scale"></a>

#### `scale`

```python
scale: float = 1.0
```

实现位置：`models/fr_gtm/src/fr_gtm/components/sensor.py:28`

<a id="sensorsingleconfig-noise_std"></a>

#### `noise_std`

```python
noise_std: float = 0.0
```

实现位置：`models/fr_gtm/src/fr_gtm/components/sensor.py:29`

实现位置：`models/fr_gtm/src/fr_gtm/components/sensor.py:15`

<a id="sensor"></a>

### `Sensor`

```python
def Sensor(cfg: SensorConfig = _DEFAULT_CONFIG, *, output_angles: OutputAngles = 'deg') -> None
```

组装 17 个物理反馈通道并施加传感器误差。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>SensorConfig</code> | <code>_DEFAULT_CONFIG</code> | 各传感器通道的偏置、比例与白噪声标准差，顺序与反馈向量一致。 |
| <code>output_angles</code> | <code>OutputAngles</code> | <code>'deg'</code> | 净值和测量值的角度表示，不改变标定单位。 |

> [!NOTE]
>
> 本块与整机输出都只保留 17 个物理反馈通道，不包含命令遥测。指令留在根输入 u 中；output 可直接用于内部闭环控制。气流角、姿态、角速率与舵位先按度制标定，再按输出选项转换。

实现位置：`models/fr_gtm/src/fr_gtm/components/sensor.py:159`
