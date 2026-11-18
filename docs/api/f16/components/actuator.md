# fr_f16.components.actuator

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

F-16 四通道执行机构配置与 std 适配。

## 公开成员

| 名称                                    | 类型 | 定义位置 |
| --------------------------------------- | ---- | -------- |
| [`F16ControlLimits`](#f16controllimits) | 类   | 本页     |
| [`F16Actuator`](#f16actuator)           | 函数 | 本页     |

## 定义

<a id="f16controllimits"></a>

### `F16ControlLimits`

```python
class F16ControlLimits(BaseModel)
```

SI 单位的控制限幅 `[thrust_N, ele_rad, ail_rad, rud_rad]`。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>thrust_cmd_limit_top</code> | <code>float</code> | 推力上限 <code>[N]</code>。 |
| <code>thrust_cmd_limit_bottom</code> | <code>float</code> | 推力下限 <code>[N]</code>。 |
| <code>thrust_rate_limit</code> | <code>float</code> | 推力变化率上限 <code>[N/s]</code>。 |
| <code>ele_cmd_limit_top</code> | <code>float</code> | 升降舵上限 <code>[rad]</code>。 |
| <code>ele_cmd_limit_bottom</code> | <code>float</code> | 升降舵下限 <code>[rad]</code>。 |
| <code>ele_rate_limit</code> | <code>float</code> | 升降舵速率上限 <code>[rad/s]</code>。 |
| <code>ail_cmd_limit_top</code> | <code>float</code> | 副翼上限 <code>[rad]</code>。 |
| <code>ail_cmd_limit_bottom</code> | <code>float</code> | 副翼下限 <code>[rad]</code>。 |
| <code>ail_rate_limit</code> | <code>float</code> | 副翼速率上限 <code>[rad/s]</code>。 |
| <code>rud_cmd_limit_top</code> | <code>float</code> | 方向舵上限 <code>[rad]</code>。 |
| <code>rud_cmd_limit_bottom</code> | <code>float</code> | 方向舵下限 <code>[rad]</code>。 |
| <code>rud_rate_limit</code> | <code>float</code> | 方向舵速率上限 <code>[rad/s]</code>。 |
| <code>lower</code> | <code>list[float]</code> | 四通道位置下限打包 <code>[N, rad, rad, rad]</code>。 |
| <code>upper</code> | <code>list[float]</code> | 四通道位置上限打包 <code>[N, rad, rad, rad]</code>。 |
| <code>rates</code> | <code>list[float]</code> | 四通道速率上限打包 <code>[N/s, rad/s, rad/s, rad/s]</code>。 |
| <code>gains</code> | <code>list[float]</code> | 四通道一阶执行机构增益打包。 |

<a id="f16controllimits-model_config"></a>

#### `model_config`

```python
model_config = ConfigDict(frozen=True, extra='forbid', allow_inf_nan=False)
```

冻结局部参数并拒绝非有限值与未知字段。

实现位置：`models/fr_f16/src/fr_f16/components/actuator.py:36`

<a id="f16controllimits-thrust_cmd_limit_top"></a>

#### `thrust_cmd_limit_top`

```python
thrust_cmd_limit_top: float = Force.lbf_to_n(19000.0)
```

实现位置：`models/fr_f16/src/fr_f16/components/actuator.py:39`

<a id="f16controllimits-thrust_cmd_limit_bottom"></a>

#### `thrust_cmd_limit_bottom`

```python
thrust_cmd_limit_bottom: float = Force.lbf_to_n(1000.0)
```

实现位置：`models/fr_f16/src/fr_f16/components/actuator.py:40`

<a id="f16controllimits-thrust_rate_limit"></a>

#### `thrust_rate_limit`

```python
thrust_rate_limit: float = Force.lbf_to_n(10000.0)
```

实现位置：`models/fr_f16/src/fr_f16/components/actuator.py:41`

<a id="f16controllimits-ele_cmd_limit_top"></a>

#### `ele_cmd_limit_top`

```python
ele_cmd_limit_top: float = np.deg2rad(25.0)
```

实现位置：`models/fr_f16/src/fr_f16/components/actuator.py:42`

<a id="f16controllimits-ele_cmd_limit_bottom"></a>

#### `ele_cmd_limit_bottom`

```python
ele_cmd_limit_bottom: float = np.deg2rad(-25.0)
```

实现位置：`models/fr_f16/src/fr_f16/components/actuator.py:43`

<a id="f16controllimits-ele_rate_limit"></a>

#### `ele_rate_limit`

```python
ele_rate_limit: float = np.deg2rad(60.0)
```

实现位置：`models/fr_f16/src/fr_f16/components/actuator.py:44`

<a id="f16controllimits-ail_cmd_limit_top"></a>

#### `ail_cmd_limit_top`

```python
ail_cmd_limit_top: float = np.deg2rad(21.5)
```

实现位置：`models/fr_f16/src/fr_f16/components/actuator.py:45`

<a id="f16controllimits-ail_cmd_limit_bottom"></a>

#### `ail_cmd_limit_bottom`

```python
ail_cmd_limit_bottom: float = np.deg2rad(-21.5)
```

实现位置：`models/fr_f16/src/fr_f16/components/actuator.py:46`

<a id="f16controllimits-ail_rate_limit"></a>

#### `ail_rate_limit`

```python
ail_rate_limit: float = np.deg2rad(80.0)
```

实现位置：`models/fr_f16/src/fr_f16/components/actuator.py:47`

<a id="f16controllimits-rud_cmd_limit_top"></a>

#### `rud_cmd_limit_top`

```python
rud_cmd_limit_top: float = np.deg2rad(30.0)
```

实现位置：`models/fr_f16/src/fr_f16/components/actuator.py:48`

<a id="f16controllimits-rud_cmd_limit_bottom"></a>

#### `rud_cmd_limit_bottom`

```python
rud_cmd_limit_bottom: float = np.deg2rad(-30.0)
```

实现位置：`models/fr_f16/src/fr_f16/components/actuator.py:49`

<a id="f16controllimits-rud_rate_limit"></a>

#### `rud_rate_limit`

```python
rud_rate_limit: float = np.deg2rad(120.0)
```

实现位置：`models/fr_f16/src/fr_f16/components/actuator.py:50`

<a id="f16controllimits-lower"></a>

#### `lower`

```python
lower: list[float]
```

返回四通道位置下限 `[N, rad, rad, rad]`。

**返回**

| 类型                     | 说明                                         |
| ------------------------ | -------------------------------------------- |
| <code>list[float]</code> | 顺序为推力、升降舵、副翼、方向舵的下限列表。 |

实现位置：`models/fr_f16/src/fr_f16/components/actuator.py:53`

<a id="f16controllimits-upper"></a>

#### `upper`

```python
upper: list[float]
```

返回四通道位置上限 `[N, rad, rad, rad]`。

**返回**

| 类型                     | 说明                                         |
| ------------------------ | -------------------------------------------- |
| <code>list[float]</code> | 顺序为推力、升降舵、副翼、方向舵的上限列表。 |

实现位置：`models/fr_f16/src/fr_f16/components/actuator.py:67`

<a id="f16controllimits-rates"></a>

#### `rates`

```python
rates: list[float]
```

返回四通道速率上限 `[N/s, rad/s, rad/s, rad/s]`。

**返回**

| 类型                     | 说明                                             |
| ------------------------ | ------------------------------------------------ |
| <code>list[float]</code> | 顺序为推力、升降舵、副翼、方向舵的速率上限列表。 |

实现位置：`models/fr_f16/src/fr_f16/components/actuator.py:81`

<a id="f16controllimits-gains"></a>

#### `gains`

```python
gains: list[float]
```

返回四通道一阶执行机构增益。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>list[float]</code> | 顺序为推力、升降舵、副翼、方向舵的增益 <code>[1.0, 20.2, 20.2, 20.2]</code>。 |

实现位置：`models/fr_f16/src/fr_f16/components/actuator.py:95`

<a id="f16controllimits-validate_limits"></a>

#### `validate_limits`

```python
def validate_limits() -> F16ControlLimits
```

检查四个位置区间和正速率。

**返回**

| 类型                          | 说明                     |
| ----------------------------- | ------------------------ |
| <code>F16ControlLimits</code> | 通过检查的执行机构配置。 |

**异常**

| 类型                    | 说明                           |
| ----------------------- | ------------------------------ |
| <code>ValueError</code> | 下限不小于上限，或速率不为正。 |

实现位置：`models/fr_f16/src/fr_f16/components/actuator.py:103`

实现位置：`models/fr_f16/src/fr_f16/components/actuator.py:14`

<a id="f16actuator"></a>

### `F16Actuator`

```python
def F16Actuator(limits: F16ControlLimits, name: str = 'actuator') -> BlockHandle
```

创建一阶推力/升降舵/副翼/方向舵执行机构动力学。

通道顺序固定为 `[thrust_N, elevator_rad, aileron_rad, rudder_rad]`。增益、速率限制和位置限制都来自同一份配置，饱和与状态积分交由 std 的 `SimpleActuator`。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>limits</code> | <code>F16ControlLimits</code> | <code>—</code> | 控制限幅配置，含位置上下限 <code>[N, rad, rad, rad]</code>、速率和增益。 |
| <code>name</code> | <code>str</code> | <code>'actuator'</code> | 子系统实例名，默认为 <code>"actuator"</code>。 |

**返回**

| 类型                     | 说明                                         |
| ------------------------ | -------------------------------------------- |
| <code>BlockHandle</code> | std <code>SimpleActuator</code> 子系统句柄。 |

实现位置：`models/fr_f16/src/fr_f16/components/actuator.py:120`
