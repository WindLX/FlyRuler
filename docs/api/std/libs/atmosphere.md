# fly_ruler_std.libs.atmosphere

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

标准大气模型 (US Standard Atmosphere 1976)。

所有函数返回 `fr.Signal` 表达式，可在 `@fr.block` 中直接使用；对外的长度、压力与温度单位分别为 m、Pa 与 K。

## 公开成员

| 名称                      | 类型 | 定义位置 |
| ------------------------- | ---- | -------- |
| [`AtmResult`](#atmresult) | 类   | 本页     |
| [`atmos76`](#atmos76)     | 函数 | 本页     |

## 定义

<a id="atmresult"></a>

### `AtmResult`

```python
class AtmResult(NamedTuple)
```

由 `atmos76` 返回的大气状态，各字段为随高度变化的信号。

<a id="atmresult-density"></a>

#### `density`

```python
density: Signal
```

空气密度 (kg/m³)。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/atmosphere.py:19`

<a id="atmresult-pressure"></a>

#### `pressure`

```python
pressure: Signal
```

静压 (Pa)。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/atmosphere.py:21`

<a id="atmresult-temperature"></a>

#### `temperature`

```python
temperature: Signal
```

温度 (K)。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/atmosphere.py:23`

<a id="atmresult-speed_of_sound"></a>

#### `speed_of_sound`

```python
speed_of_sound: Signal
```

声速 (m/s)。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/atmosphere.py:25`

<a id="atmresult-pressure_ratio"></a>

#### `pressure_ratio`

```python
pressure_ratio: Signal
```

压力比 `p / p0`。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/atmosphere.py:27`

<a id="atmresult-density_ratio"></a>

#### `density_ratio`

```python
density_ratio: Signal
```

密度比 `rho / rho0`。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/atmosphere.py:29`

<a id="atmresult-sqrt_density_ratio"></a>

#### `sqrt_density_ratio`

```python
sqrt_density_ratio: Signal
```

密度比的平方根 `sqrt(rho / rho0)`，用于当量空速换算。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/atmosphere.py:31`

<a id="atmresult-temp_ratio"></a>

#### `temp_ratio`

```python
temp_ratio: Signal
```

温度比 `T / T0`。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/atmosphere.py:33`

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/atmosphere.py:16`

<a id="atmos76"></a>

### `atmos76`

```python
def atmos76(altitude: Signal) -> AtmResult
```

计算 US Standard Atmosphere 1976 大气状态。

模型覆盖对流层与平流层，几何高度被裁剪到 0–11000 m。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>altitude</code> | <code>Signal</code> | <code>—</code> | 几何高度 (m)。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>AtmResult</code> | 密度 (kg/m³)、压力 (Pa)、温度 (K)、声速 (m/s) 及四个 |
| <code>AtmResult</code> | 无量纲比值随高度变化的信号。 |

```python
import fly_ruler_core as fr
from fly_ruler_std.libs.atmosphere import atmos76

@fr.block
def AirData():
    altitude = fr.input("altitude", (1,), unit="m")
    atmosphere = atmos76(altitude)
    fr.output("density", atmosphere.density, dim=(1,), unit="kg/m^3")
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/atmosphere.py:37`
