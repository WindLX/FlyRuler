# fly_ruler_std.blocks.wind.steady

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

基于 MIL-F-8785C 的风切变与稳定风 Block。

## 公开成员

| 名称                                    | 类型 | 定义位置 |
| --------------------------------------- | ---- | -------- |
| [`WindShearConfig`](#windshearconfig)   | 类   | 本页     |
| [`WindShear`](#windshear)               | 函数 | 本页     |
| [`SteadyWindConfig`](#steadywindconfig) | 类   | 本页     |
| [`SteadyWind`](#steadywind)             | 函数 | 本页     |

## 定义

<a id="windshearconfig"></a>

### `WindShearConfig`

```python
class WindShearConfig(BaseModel)
```

风切变模型的编译期配置。

<a id="windshearconfig-runway_altitude"></a>

#### `runway_altitude`

```python
runway_altitude: float = 0.0
```

跑道高度，单位 m，用于计算离地高度。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/wind/steady.py:13`

<a id="windshearconfig-expose_params"></a>

#### `expose_params`

```python
expose_params: bool = True
```

是否把跑道高度声明为运行时参数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/wind/steady.py:15`

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/wind/steady.py:10`

<a id="windshear"></a>

### `WindShear`

```python
def WindShear(cfg: WindShearConfig = _DEFAULT_SHEAR_CONFIG)
```

按 MIL-F-8785C 对数风廓线计算风切变因子。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>WindShearConfig</code> | <code>_DEFAULT_SHEAR_CONFIG</code> | 风切变配置，<code>runway_altitude</code> 为跑道高度，<code>expose_params</code> 决定跑道高度是参数还是常量。 |

> [!NOTE]
>
> 输入 `altitude` 为离地高度，单位 m。计算先把高度换算成英尺并把参考高度截断到 `[1, 1000]` ft，再按 `1 / 1.8 * ln(h / 0.15) / ln(20 / 0.15)` 取剪切因子。输出 `shear_factor` 为无量纲因子。

```python
@fr.system
def Sys():
    altitude = fr.input("altitude", (1,))
    shear = WindShear(WindShearConfig(expose_params=False), name="shear")
    altitude >> shear.altitude
    fr.export(factor=shear.shear_factor)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/wind/steady.py:24`

<a id="steadywindconfig"></a>

### `SteadyWindConfig`

```python
class SteadyWindConfig(BaseModel)
```

稳定风模型的编译期配置。

<a id="steadywindconfig-enable_wind_shear"></a>

#### `enable_wind_shear`

```python
enable_wind_shear: bool = False
```

是否接收风切变因子输入，为 `False` 时因子取 1。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/wind/steady.py:82`

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/wind/steady.py:79`

<a id="steadywind"></a>

### `SteadyWind`

```python
def SteadyWind(cfg: SteadyWindConfig = _DEFAULT_STEADY_CONFIG)
```

把参考高度风速与风向投影为机体系稳定风。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>SteadyWindConfig</code> | <code>_DEFAULT_STEADY_CONFIG</code> | 稳定风配置，<code>enable_wind_shear</code> 决定是否接收切变因子。 |

> [!NOTE]
>
> 输入 `DCM` 为体 FRD 到 NED 的方向余弦矩阵，`wind_speed` 与 `wind_direction` 为参考高度风速与风向；启用切变时另有输入 `wind_shear_factor`。风矢量在水平面内按风向分解并乘切变因子，再左乘 `DCM.T` 得机体系风速。输出 `steady_wind` 为机体系风速，单位 m/s。

```python
@fr.system
def Sys():
    dcm = fr.input("DCM", (3, 3))
    speed = fr.input("wind_speed", (1,))
    direction = fr.input("wind_direction", (1,))
    wind = SteadyWind(SteadyWindConfig(), name="wind")
    dcm >> wind.DCM
    speed >> wind.wind_speed
    direction >> wind.wind_direction
    fr.export(steady=wind.steady_wind)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/wind/steady.py:91`
