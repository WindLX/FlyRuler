# fr_f16.components.airdata

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

F-16 空气数据与前缘襟翼初值的数值契约。

## 公开成员

| 名称                                        | 类型 | 定义位置 |
| ------------------------------------------- | ---- | -------- |
| [`F16AtmosphereModel`](#f16atmospheremodel) | 属性 | 本页     |
| [`AtmosResult`](#atmosresult)               | 类   | 本页     |
| [`atmosphere_si`](#atmosphere_si)           | 函数 | 本页     |
| [`initial_lef`](#initial_lef)               | 函数 | 本页     |

## 定义

<a id="f16atmospheremodel"></a>

### `F16AtmosphereModel`

```python
F16AtmosphereModel = Literal['pyf16', 'atmos76']
```

可选 pyf16 参考大气或 US Standard 1976。

实现位置：`models/fr_f16/src/fr_f16/components/airdata.py:13`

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

实现位置：`models/fr_f16/src/fr_f16/components/airdata.py:30`

<a id="atmosresult-qbar_pa"></a>

#### `qbar_pa`

```python
qbar_pa: Signal
```

实现位置：`models/fr_f16/src/fr_f16/components/airdata.py:31`

<a id="atmosresult-ps_pa"></a>

#### `ps_pa`

```python
ps_pa: Signal
```

实现位置：`models/fr_f16/src/fr_f16/components/airdata.py:32`

<a id="atmosresult-qbar_psf"></a>

#### `qbar_psf`

```python
qbar_psf: Signal
```

实现位置：`models/fr_f16/src/fr_f16/components/airdata.py:33`

<a id="atmosresult-ps_psf"></a>

#### `ps_psf`

```python
ps_psf: Signal
```

实现位置：`models/fr_f16/src/fr_f16/components/airdata.py:34`

实现位置：`models/fr_f16/src/fr_f16/components/airdata.py:19`

<a id="atmosphere_si"></a>

### `atmosphere_si`

```python
def atmosphere_si(atmosphere: F16AtmosphereModel, altitude_m: Signal, tas_mps: Signal) -> AtmosResult
```

按编译期配置选择 SI 空气数据表达式。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>atmosphere</code> | <code>F16AtmosphereModel</code> | <code>—</code> | pyf16 或 atmos76 大气口径。 |
| <code>altitude_m</code> | <code>Signal</code> | <code>—</code> | 海拔高度 [m]。 |
| <code>tas_mps</code> | <code>Signal</code> | <code>—</code> | 真空速 [m/s]。 |

**返回**

| 类型                     | 说明                              |
| ------------------------ | --------------------------------- |
| <code>AtmosResult</code> | 含 SI 与 psf 压力的符号空气数据。 |

**异常**

| 类型                    | 说明               |
| ----------------------- | ------------------ |
| <code>ValueError</code> | 大气口径未受支持。 |

实现位置：`models/fr_f16/src/fr_f16/components/airdata.py:93`

<a id="initial_lef"></a>

### `initial_lef`

```python
def initial_lef(altitude_m: float, tas_mps: float, alpha_rad: float, atmosphere: F16AtmosphereModel = 'pyf16') -> float
```

计算配平状态下的前缘襟翼角。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>altitude_m</code> | <code>float</code> | <code>—</code> | 海拔高度 <code>[m]</code>。 |
| <code>tas_mps</code> | <code>float</code> | <code>—</code> | 真空速 <code>[m/s]</code>。 |
| <code>alpha_rad</code> | <code>float</code> | <code>—</code> | 迎角 <code>[rad]</code>。 |
| <code>atmosphere</code> | <code>F16AtmosphereModel</code> | <code>'pyf16'</code> | 空气数据模型，<code>"pyf16"</code> 或 <code>"atmos76"</code>。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>float</code> | 前缘襟翼角 <code>[rad]</code>，裁剪到 0~25 deg 等效范围。 |

**异常**

| 类型                    | 说明                                       |
| ----------------------- | ------------------------------------------ |
| <code>ValueError</code> | <code>atmosphere</code> 不是支持的模型名。 |

实现位置：`models/fr_f16/src/fr_f16/components/airdata.py:167`
