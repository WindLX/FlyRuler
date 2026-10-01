# fr_f16.model

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

F-16 HIFI 气动系数与 SI 载荷表达式。

## 公开成员

| 名称                                    | 类型 | 定义位置 |
| --------------------------------------- | ---- | -------- |
| [`AtmosResult`](#atmosresult)           | 类   | 本页     |
| [`AeroCoefficients`](#aerocoefficients) | 类   | 本页     |
| [`AeroLoads`](#aeroloads)               | 类   | 本页     |
| [`pyf16_atmos_si`](#pyf16_atmos_si)     | 函数 | 本页     |
| [`atmos76_si`](#atmos76_si)             | 函数 | 本页     |

## 定义

<a id="atmosresult"></a>

### `AtmosResult`

```python
class AtmosResult(NamedTuple)
```

换算到 SI 压力单位的 pyf16 大气结果。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>mach</code> | <code>Signal</code> | 马赫数。 |
| <code>qbar_pa</code> | <code>Signal</code> | 动压 <code>[Pa]</code>。 |
| <code>ps_pa</code> | <code>Signal</code> | 静压 <code>[Pa]</code>。 |
| <code>qbar_psf</code> | <code>Signal</code> | 动压 <code>[psf]</code>，保留源单位。 |
| <code>ps_psf</code> | <code>Signal</code> | 静压 <code>[psf]</code>，保留源单位。 |

<a id="atmosresult-mach"></a>

#### `mach`

```python
mach: Signal
```

实现位置：`models/fr_f16/src/fr_f16/model.py:24`

<a id="atmosresult-qbar_pa"></a>

#### `qbar_pa`

```python
qbar_pa: Signal
```

实现位置：`models/fr_f16/src/fr_f16/model.py:25`

<a id="atmosresult-ps_pa"></a>

#### `ps_pa`

```python
ps_pa: Signal
```

实现位置：`models/fr_f16/src/fr_f16/model.py:26`

<a id="atmosresult-qbar_psf"></a>

#### `qbar_psf`

```python
qbar_psf: Signal
```

实现位置：`models/fr_f16/src/fr_f16/model.py:27`

<a id="atmosresult-ps_psf"></a>

#### `ps_psf`

```python
ps_psf: Signal
```

实现位置：`models/fr_f16/src/fr_f16/model.py:28`

实现位置：`models/fr_f16/src/fr_f16/model.py:13`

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

实现位置：`models/fr_f16/src/fr_f16/model.py:43`

<a id="aerocoefficients-c_z"></a>

#### `c_z`

```python
c_z: Signal
```

实现位置：`models/fr_f16/src/fr_f16/model.py:44`

<a id="aerocoefficients-c_m"></a>

#### `c_m`

```python
c_m: Signal
```

实现位置：`models/fr_f16/src/fr_f16/model.py:45`

<a id="aerocoefficients-c_y"></a>

#### `c_y`

```python
c_y: Signal
```

实现位置：`models/fr_f16/src/fr_f16/model.py:46`

<a id="aerocoefficients-c_n"></a>

#### `c_n`

```python
c_n: Signal
```

实现位置：`models/fr_f16/src/fr_f16/model.py:47`

<a id="aerocoefficients-c_l"></a>

#### `c_l`

```python
c_l: Signal
```

实现位置：`models/fr_f16/src/fr_f16/model.py:48`

实现位置：`models/fr_f16/src/fr_f16/model.py:31`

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

实现位置：`models/fr_f16/src/fr_f16/model.py:66`

<a id="aeroloads-force_body"></a>

#### `force_body`

```python
force_body: Signal
```

实现位置：`models/fr_f16/src/fr_f16/model.py:67`

<a id="aeroloads-moment_body"></a>

#### `moment_body`

```python
moment_body: Signal
```

实现位置：`models/fr_f16/src/fr_f16/model.py:68`

<a id="aeroloads-mach"></a>

#### `mach`

```python
mach: Signal
```

实现位置：`models/fr_f16/src/fr_f16/model.py:69`

<a id="aeroloads-qbar_pa"></a>

#### `qbar_pa`

```python
qbar_pa: Signal
```

实现位置：`models/fr_f16/src/fr_f16/model.py:70`

<a id="aeroloads-ps_pa"></a>

#### `ps_pa`

```python
ps_pa: Signal
```

实现位置：`models/fr_f16/src/fr_f16/model.py:71`

<a id="aeroloads-tas"></a>

#### `tas`

```python
tas: Signal
```

实现位置：`models/fr_f16/src/fr_f16/model.py:72`

<a id="aeroloads-alpha"></a>

#### `alpha`

```python
alpha: Signal
```

实现位置：`models/fr_f16/src/fr_f16/model.py:73`

<a id="aeroloads-beta"></a>

#### `beta`

```python
beta: Signal
```

实现位置：`models/fr_f16/src/fr_f16/model.py:74`

实现位置：`models/fr_f16/src/fr_f16/model.py:51`

<a id="pyf16_atmos_si"></a>

### `pyf16_atmos_si`

```python
def pyf16_atmos_si(altitude_m: Signal, tas_mps: Signal) -> AtmosResult
```

用 SI 输入和压力输出复现 pyf16 大气近似。

该近似使用源模型的温跃层假设：高度超过 35000 ft 时温度固定为 390 R，否则按 519 R 的线性递减率计算。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>altitude_m</code> | <code>Signal</code> | <code>—</code> | 海拔高度 <code>[m]</code>。 |
| <code>tas_mps</code> | <code>Signal</code> | <code>—</code> | 真空速 <code>[m/s]</code>。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>AtmosResult</code> | 含马赫数、SI 与 psf 压力的 <code>AtmosResult</code>。 |

实现位置：`models/fr_f16/src/fr_f16/model.py:77`

<a id="atmos76_si"></a>

### `atmos76_si`

```python
def atmos76_si(altitude_m: Signal, tas_mps: Signal) -> AtmosResult
```

把 std 的 atmos76 空气数据适配到 F-16 大气接口。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>altitude_m</code> | <code>Signal</code> | <code>—</code> | 海拔高度 <code>[m]</code>，内部按对流层顶截断。 |
| <code>tas_mps</code> | <code>Signal</code> | <code>—</code> | 真空速 <code>[m/s]</code>。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>AtmosResult</code> | 含马赫数、SI 与 psf 压力的 <code>AtmosResult</code>。 |

实现位置：`models/fr_f16/src/fr_f16/model.py:109`
