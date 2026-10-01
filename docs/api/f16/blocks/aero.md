# fr_f16.blocks.aero

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

F-16 HIFI 气动载荷块。

## 公开成员

| 名称                                      | 类型 | 定义位置 |
| ----------------------------------------- | ---- | -------- |
| [`AeroCoefficients`](#aerocoefficients)   | 类   | 本页     |
| [`AeroLoads`](#aeroloads)                 | 类   | 本页     |
| [`hifi_coefficients`](#hifi_coefficients) | 函数 | 本页     |
| [`aero_loads`](#aero_loads)               | 函数 | 本页     |
| [`F16Aero`](#f16aero)                     | 函数 | 本页     |

## 定义

<a id="aerocoefficients"></a>

### `AeroCoefficients`

```python
class AeroCoefficients(NamedTuple)
```

pyf16 使用的 F-16 气动系数顺序。

**属性**

| 名称             | 类型                | 说明              |
| ---------------- | ------------------- | ----------------- |
| <code>c_x</code> | <code>Signal</code> | 轴向力系数 CX。   |
| <code>c_z</code> | <code>Signal</code> | 法向力系数 CZ。   |
| <code>c_m</code> | <code>Signal</code> | 俯仰力矩系数 Cm。 |
| <code>c_y</code> | <code>Signal</code> | 侧向力系数 CY。   |
| <code>c_n</code> | <code>Signal</code> | 偏航力矩系数 Cn。 |
| <code>c_l</code> | <code>Signal</code> | 滚转力矩系数 Cl。 |

<a id="aerocoefficients-c_x"></a>

#### `c_x`

```python
c_x: Signal
```

实现位置：`models/fr_f16/src/fr_f16/blocks/aero.py:29`

<a id="aerocoefficients-c_z"></a>

#### `c_z`

```python
c_z: Signal
```

实现位置：`models/fr_f16/src/fr_f16/blocks/aero.py:30`

<a id="aerocoefficients-c_m"></a>

#### `c_m`

```python
c_m: Signal
```

实现位置：`models/fr_f16/src/fr_f16/blocks/aero.py:31`

<a id="aerocoefficients-c_y"></a>

#### `c_y`

```python
c_y: Signal
```

实现位置：`models/fr_f16/src/fr_f16/blocks/aero.py:32`

<a id="aerocoefficients-c_n"></a>

#### `c_n`

```python
c_n: Signal
```

实现位置：`models/fr_f16/src/fr_f16/blocks/aero.py:33`

<a id="aerocoefficients-c_l"></a>

#### `c_l`

```python
c_l: Signal
```

实现位置：`models/fr_f16/src/fr_f16/blocks/aero.py:34`

实现位置：`models/fr_f16/src/fr_f16/blocks/aero.py:17`

<a id="aeroloads"></a>

### `AeroLoads`

```python
class AeroLoads(NamedTuple)
```

SI 单位的 F-16 气动载荷与派生大气数据。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>coefficients</code> | <code>Signal</code> | 6 元系数向量 <code>[CX, CZ, Cm, CY, Cn, Cl]</code>。 |
| <code>force_body</code> | <code>Signal</code> | FRD 机体力 <code>[N]</code>。 |
| <code>moment_body</code> | <code>Signal</code> | FRD 机体力矩 <code>[N*m]</code>。 |
| <code>mach</code> | <code>Signal</code> | 马赫数。 |
| <code>qbar_pa</code> | <code>Signal</code> | 动压 <code>[Pa]</code>。 |
| <code>ps_pa</code> | <code>Signal</code> | 静压 <code>[Pa]</code>。 |
| <code>tas</code> | <code>Signal</code> | 真空速 <code>[m/s]</code>。 |
| <code>alpha</code> | <code>Signal</code> | 迎角 <code>[rad]</code>。 |
| <code>beta</code> | <code>Signal</code> | 侧滑角 <code>[rad]</code>。 |

<a id="aeroloads-coefficients"></a>

#### `coefficients`

```python
coefficients: Signal
```

实现位置：`models/fr_f16/src/fr_f16/blocks/aero.py:52`

<a id="aeroloads-force_body"></a>

#### `force_body`

```python
force_body: Signal
```

实现位置：`models/fr_f16/src/fr_f16/blocks/aero.py:53`

<a id="aeroloads-moment_body"></a>

#### `moment_body`

```python
moment_body: Signal
```

实现位置：`models/fr_f16/src/fr_f16/blocks/aero.py:54`

<a id="aeroloads-mach"></a>

#### `mach`

```python
mach: Signal
```

实现位置：`models/fr_f16/src/fr_f16/blocks/aero.py:55`

<a id="aeroloads-qbar_pa"></a>

#### `qbar_pa`

```python
qbar_pa: Signal
```

实现位置：`models/fr_f16/src/fr_f16/blocks/aero.py:56`

<a id="aeroloads-ps_pa"></a>

#### `ps_pa`

```python
ps_pa: Signal
```

实现位置：`models/fr_f16/src/fr_f16/blocks/aero.py:57`

<a id="aeroloads-tas"></a>

#### `tas`

```python
tas: Signal
```

实现位置：`models/fr_f16/src/fr_f16/blocks/aero.py:58`

<a id="aeroloads-alpha"></a>

#### `alpha`

```python
alpha: Signal
```

实现位置：`models/fr_f16/src/fr_f16/blocks/aero.py:59`

<a id="aeroloads-beta"></a>

#### `beta`

```python
beta: Signal
```

实现位置：`models/fr_f16/src/fr_f16/blocks/aero.py:60`

实现位置：`models/fr_f16/src/fr_f16/blocks/aero.py:37`

<a id="hifi_coefficients"></a>

### `hifi_coefficients`

```python
def hifi_coefficients(cfg: F16Config, tas_mps: Signal, alpha_rad: Signal, beta_rad: Signal, omega_body: Signal, control: Signal, d_lef_rad: Signal) -> AeroCoefficients
```

由 SI 状态与控制信号计算 HIFI 系数。

查表前把弧度换算为度，并按 pyf16 的 LEF、阻尼、副翼、方向舵和 `eta` 修正项组合成总系数。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>F16Config</code> | <code>—</code> | F-16 配置，提供几何常数与重心纵向位置。 |
| <code>tas_mps</code> | <code>Signal</code> | <code>—</code> | 真空速 <code>[m/s]</code>。 |
| <code>alpha_rad</code> | <code>Signal</code> | <code>—</code> | 迎角 <code>[rad]</code>。 |
| <code>beta_rad</code> | <code>Signal</code> | <code>—</code> | 侧滑角 <code>[rad]</code>。 |
| <code>omega_body</code> | <code>Signal</code> | <code>—</code> | FRD 机体角速度 <code>[rad/s]</code>，顺序 <code>[p, q, r]</code>。 |
| <code>control</code> | <code>Signal</code> | <code>—</code> | 实际控制 <code>[thrust_N, elevator_rad, aileron_rad, rudder_rad]</code>。 |
| <code>d_lef_rad</code> | <code>Signal</code> | <code>—</code> | 前缘襟翼偏角 <code>[rad]</code>，对应 0~25 deg 行程。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>AeroCoefficients</code> | 六分量气动系数 <code>AeroCoefficients</code>。 |

实现位置：`models/fr_f16/src/fr_f16/blocks/aero.py:180`

<a id="aero_loads"></a>

### `aero_loads`

```python
def aero_loads(cfg: F16Config, vel_air_body: Signal, omega_air_body: Signal, altitude_m: Signal, control: Signal, d_lef_rad: Signal, coefficient_scale: Signal) -> AeroLoads
```

由空气相对 FRD 运动计算含不确定度的 HIFI 载荷。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>F16Config</code> | <code>—</code> | F-16 配置，提供气动参考量与迎角/侧滑角限幅。 |
| <code>vel_air_body</code> | <code>Signal</code> | <code>—</code> | 空气相对速度，FRD <code>[m/s]</code>。 |
| <code>omega_air_body</code> | <code>Signal</code> | <code>—</code> | 空气相对角速度，FRD <code>[rad/s]</code>。 |
| <code>altitude_m</code> | <code>Signal</code> | <code>—</code> | 海拔高度 <code>[m]</code>。 |
| <code>control</code> | <code>Signal</code> | <code>—</code> | 实际控制 <code>[thrust_N, elevator_rad, aileron_rad, rudder_rad]</code>。 |
| <code>d_lef_rad</code> | <code>Signal</code> | <code>—</code> | 前缘襟翼偏角 <code>[rad]</code>。 |
| <code>coefficient_scale</code> | <code>Signal</code> | <code>—</code> | 六分量系数的逐项相对缩放因子。 |

**返回**

| 类型                   | 说明                                             |
| ---------------------- | ------------------------------------------------ |
| <code>AeroLoads</code> | SI 单位的载荷与大气数据 <code>AeroLoads</code>。 |

实现位置：`models/fr_f16/src/fr_f16/blocks/aero.py:445`

<a id="f16aero"></a>

### `F16Aero`

```python
def F16Aero(cfg: F16Config) -> None
```

由空气相对运动计算含不确定度的 F-16 HIFI 力与力矩。

六个相对系数扰动遵循导出的 pyf16 顺序 `[CX, CZ, Cm, CY, Cn, Cl]`；零扰动精确保留标称 HIFI 查表结果。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>F16Config</code> | <code>—</code> | F-16 配置，提供大气模型、几何常数与不确定度上界。 |

> [!NOTE]
>
> 输入 `control` 顺序为 `[thrust_N, ele_rad, ail_rad, rud_rad]`；力/力矩装配把系数顺序映射回 FRD `[X, Y, Z]`/`[L, M, N]`。

实现位置：`models/fr_f16/src/fr_f16/blocks/aero.py:507`
