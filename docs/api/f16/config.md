# fr_f16.config

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

F-16 局部配置的整机聚合与共享几何注入。

## 公开成员

| 名称                      | 类型 | 定义位置 |
| ------------------------- | ---- | -------- |
| [`F16Config`](#f16config) | 类   | 本页     |

## 定义

<a id="f16config"></a>

### `F16Config`

```python
class F16Config(BaseModel)
```

组合物理配置，运行期初值由 init 模块提供。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>mass</code> | <code>F16MassConfig</code> | 质量与惯量。 |
| <code>aero</code> | <code>F16AeroConfig</code> | HIFI 几何、包线与大气。 |
| <code>actuator</code> | <code>F16ControlLimits</code> | 四通道执行机构限幅。 |
| <code>lef</code> | <code>F16LEFConfig</code> | 前缘襟翼调度大气。 |
| <code>wind</code> | <code>F16WindConfig</code> | 稳态风与 Dryden 尺度。 |
| <code>propulsion</code> | <code>F16PropulsionConfig</code> | 轴向推力扰动。 |
| <code>sensor_noise</code> | <code>F16SensorNoiseConfig</code> | 23 通道噪声尺度。 |
| <code>ground</code> | <code>GroundContactConfig</code> | std 起落架接触配置，默认关闭。 |

<a id="f16config-model_config"></a>

#### `model_config`

```python
model_config = ConfigDict(frozen=True, extra='forbid')
```

冻结整机聚合；std ground 保留其自身的可变契约。

实现位置：`models/fr_f16/src/fr_f16/config.py:36`

<a id="f16config-mass"></a>

#### `mass`

```python
mass: F16MassConfig = F16MassConfig()
```

实现位置：`models/fr_f16/src/fr_f16/config.py:38`

<a id="f16config-aero"></a>

#### `aero`

```python
aero: F16AeroConfig = F16AeroConfig()
```

实现位置：`models/fr_f16/src/fr_f16/config.py:39`

<a id="f16config-actuator"></a>

#### `actuator`

```python
actuator: F16ControlLimits = F16ControlLimits()
```

实现位置：`models/fr_f16/src/fr_f16/config.py:40`

<a id="f16config-lef"></a>

#### `lef`

```python
lef: F16LEFConfig = F16LEFConfig()
```

实现位置：`models/fr_f16/src/fr_f16/config.py:41`

<a id="f16config-wind"></a>

#### `wind`

```python
wind: F16WindConfig = F16WindConfig()
```

实现位置：`models/fr_f16/src/fr_f16/config.py:42`

<a id="f16config-propulsion"></a>

#### `propulsion`

```python
propulsion: F16PropulsionConfig = F16PropulsionConfig()
```

实现位置：`models/fr_f16/src/fr_f16/config.py:43`

<a id="f16config-sensor_noise"></a>

#### `sensor_noise`

```python
sensor_noise: F16SensorNoiseConfig = F16SensorNoiseConfig()
```

实现位置：`models/fr_f16/src/fr_f16/config.py:44`

<a id="f16config-ground"></a>

#### `ground`

```python
ground: GroundContactConfig = _build_ground_config(F16MassConfig())
```

实现位置：`models/fr_f16/src/fr_f16/config.py:45`

<a id="f16config-default"></a>

#### `default`

```python
def default(*, enable_ground: bool = False, atmosphere: F16AtmosphereModel = 'pyf16', mass: F16MassConfig | None = None, aero: F16AeroConfig | None = None) -> F16Config
```

显式注入共享翼展、大气与起落架静载荷。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>enable_ground</code> | <code>bool</code> | <code>False</code> | 是否装配地面接触。 |
| <code>atmosphere</code> | <code>F16AtmosphereModel</code> | <code>'pyf16'</code> | 气动与 LEF 的共同大气口径；显式 aero 优先。 |
| <code>mass</code> | <code>F16MassConfig \| None</code> | <code>None</code> | 标称质量配置，省略用默认。 |
| <code>aero</code> | <code>F16AeroConfig \| None</code> | <code>None</code> | 气动配置，省略按 atmosphere 构造。 |

**返回**

| 类型                   | 说明                                           |
| ---------------------- | ---------------------------------------------- |
| <code>F16Config</code> | 新配置；后续替换局部配置不会隐式重建其他模块。 |

实现位置：`models/fr_f16/src/fr_f16/config.py:49`

实现位置：`models/fr_f16/src/fr_f16/config.py:22`
