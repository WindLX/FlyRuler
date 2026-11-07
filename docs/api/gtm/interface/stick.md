# fr_gtm.interface.stick

> 本页由 `fr-docs gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

把 fly_stick 的设备快照转换为 GTM 四通道操纵命令。

## 公开成员

| 名称                          | 类型 | 定义位置 |
| ----------------------------- | ---- | -------- |
| [`StickConfig`](#stickconfig) | 类   | 本页     |
| [`to_command`](#to_command)   | 函数 | 本页     |

## 定义

<a id="stickconfig"></a>

### `StickConfig`

```python
class StickConfig(roll_axis: str = 'ABS_X', pitch_axis: str = 'ABS_Y', yaw_axis: str = 'ABS_RZ', throttle_axis: str | None = 'ABS_THROTTLE', invert_roll: bool = False, invert_pitch: bool = False, invert_yaw: bool = False, invert_throttle: bool = False, control_scale: float = 0.6, nominal_throttle: float = 40.0, axis_deadband: float = 0.03)
```

轴别名、方向与操纵幅度；设备标定与连接由 fly_stick 管理。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>roll_axis</code> | <code>str</code> | <code>'ABS_X'</code> | 滚转轴别名。 |
| <code>pitch_axis</code> | <code>str</code> | <code>'ABS_Y'</code> | 俯仰轴别名。 |
| <code>yaw_axis</code> | <code>str</code> | <code>'ABS_RZ'</code> | 偏航轴别名。 |
| <code>throttle_axis</code> | <code>str \| None</code> | <code>'ABS_THROTTLE'</code> | 可选油门轴别名，None 表示不用油门轴。 |
| <code>invert_roll</code> | <code>bool</code> | <code>False</code> | 相对默认负向映射反转滚转轴。 |
| <code>invert_pitch</code> | <code>bool</code> | <code>False</code> | 相对默认负向映射反转俯仰轴。 |
| <code>invert_yaw</code> | <code>bool</code> | <code>False</code> | 相对默认负向映射反转偏航轴。 |
| <code>invert_throttle</code> | <code>bool</code> | <code>False</code> | 相对默认负向映射反转油门轴。 |
| <code>control_scale</code> | <code>float</code> | <code>0.6</code> | 舵面正负行程比例，范围 [0,1]。 |
| <code>nominal_throttle</code> | <code>float</code> | <code>40.0</code> | 没有油门轴时的油门指令，%。 |
| <code>axis_deadband</code> | <code>float</code> | <code>0.03</code> | 舵面中心死区，范围 [0,1)，其余行程线性重标定。 |

<a id="stickconfig-roll_axis"></a>

#### `roll_axis`

```python
roll_axis: str = 'ABS_X'
```

滚转轴别名。

实现位置：`models/fr_gtm/src/fr_gtm/interface/stick.py:37`

<a id="stickconfig-pitch_axis"></a>

#### `pitch_axis`

```python
pitch_axis: str = 'ABS_Y'
```

俯仰轴别名。

实现位置：`models/fr_gtm/src/fr_gtm/interface/stick.py:39`

<a id="stickconfig-yaw_axis"></a>

#### `yaw_axis`

```python
yaw_axis: str = 'ABS_RZ'
```

偏航轴别名。

实现位置：`models/fr_gtm/src/fr_gtm/interface/stick.py:41`

<a id="stickconfig-throttle_axis"></a>

#### `throttle_axis`

```python
throttle_axis: str | None = 'ABS_THROTTLE'
```

可选油门轴别名；None 禁用。

实现位置：`models/fr_gtm/src/fr_gtm/interface/stick.py:43`

<a id="stickconfig-invert_roll"></a>

#### `invert_roll`

```python
invert_roll: bool = False
```

相对默认负向映射反转滚转轴。

实现位置：`models/fr_gtm/src/fr_gtm/interface/stick.py:45`

<a id="stickconfig-invert_pitch"></a>

#### `invert_pitch`

```python
invert_pitch: bool = False
```

相对默认负向映射反转俯仰轴。

实现位置：`models/fr_gtm/src/fr_gtm/interface/stick.py:47`

<a id="stickconfig-invert_yaw"></a>

#### `invert_yaw`

```python
invert_yaw: bool = False
```

相对默认负向映射反转偏航轴。

实现位置：`models/fr_gtm/src/fr_gtm/interface/stick.py:49`

<a id="stickconfig-invert_throttle"></a>

#### `invert_throttle`

```python
invert_throttle: bool = False
```

相对默认负向映射反转油门轴。

实现位置：`models/fr_gtm/src/fr_gtm/interface/stick.py:51`

<a id="stickconfig-control_scale"></a>

#### `control_scale`

```python
control_scale: float = 0.6
```

舵面行程比例 [0,1]。

实现位置：`models/fr_gtm/src/fr_gtm/interface/stick.py:53`

<a id="stickconfig-nominal_throttle"></a>

#### `nominal_throttle`

```python
nominal_throttle: float = 40.0
```

无油门轴时的固定油门指令，%。

实现位置：`models/fr_gtm/src/fr_gtm/interface/stick.py:55`

<a id="stickconfig-axis_deadband"></a>

#### `axis_deadband`

```python
axis_deadband: float = 0.03
```

舵面死区 [0,1)。

实现位置：`models/fr_gtm/src/fr_gtm/interface/stick.py:57`

<a id="stickconfig-__init__"></a>

#### `__init__`

```python
def __init__(roll_axis: str = 'ABS_X', pitch_axis: str = 'ABS_Y', yaw_axis: str = 'ABS_RZ', throttle_axis: str | None = 'ABS_THROTTLE', invert_roll: bool = False, invert_pitch: bool = False, invert_yaw: bool = False, invert_throttle: bool = False, control_scale: float = 0.6, nominal_throttle: float = 40.0, axis_deadband: float = 0.03) -> None
```

实现位置：`models/fr_gtm/src/fr_gtm/interface/stick.py`

实现位置：`models/fr_gtm/src/fr_gtm/interface/stick.py:19`

<a id="to_command"></a>

### `to_command`

```python
def to_command(state: _StickSnapshot, description: DeviceDescription, cfg: GTMConfig, *, config: StickConfig = _DEFAULT_CONFIG) -> fr.NumpyArray
```

读取必需操纵轴并映射为 [升降舵deg,副翼deg,方向舵deg,油门%]。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>state</code> | <code>_StickSnapshot</code> | <code>—</code> | fly_stick 完整设备快照，不是事件差分。 |
| <code>description</code> | <code>DeviceDescription</code> | <code>—</code> | 设备 profile，定义硬件轴到别名的映射。 |
| <code>cfg</code> | <code>GTMConfig</code> | <code>—</code> | 提供舵面与发动机指令边界的整机配置。 |
| <code>config</code> | <code>StickConfig</code> | <code>_DEFAULT_CONFIG</code> | 轴映射与手感设置。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>fr.NumpyArray</code> | 形状 (4,) 的 float64 命令，按配置限幅；不构造模型 u 向量。 |

**异常**

| 类型                    | 说明                               |
| ----------------------- | ---------------------------------- |
| <code>KeyError</code>   | 必需的俯仰、滚转或偏航轴别名缺失。 |
| <code>ValueError</code> | 轴值不是有限值。                   |

实现位置：`models/fr_gtm/src/fr_gtm/interface/stick.py:72`
