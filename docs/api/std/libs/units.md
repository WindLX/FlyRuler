# fly_ruler_std.libs.units

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

FlyRuler 标准单位换算库。

换算因子取自 NIST / ISO 定义。本模块是“对外 SI”约定的显式例外：函数在英制与 SI 单位之间做显式换算，输入与输出单位由函数名给出。

## 公开成员

| 名称                          | 类型 | 定义位置 |
| ----------------------------- | ---- | -------- |
| [`Length`](#length)           | 类   | 本页     |
| [`Speed`](#speed)             | 类   | 本页     |
| [`Mass`](#mass)               | 类   | 本页     |
| [`Force`](#force)             | 类   | 本页     |
| [`Moment`](#moment)           | 类   | 本页     |
| [`Inertia`](#inertia)         | 类   | 本页     |
| [`Pressure`](#pressure)       | 类   | 本页     |
| [`Temperature`](#temperature) | 类   | 本页     |
| [`Angle`](#angle)             | 类   | 本页     |

## 定义

<a id="length"></a>

### `Length`

```python
class Length
```

长度单位换算。

<a id="length-ft_to_m"></a>

#### `FT_TO_M`

```python
FT_TO_M: float = 0.3048
```

英尺到米的换算因子，精确值。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:17`

<a id="length-in_to_m"></a>

#### `IN_TO_M`

```python
IN_TO_M: float = 0.0254
```

英寸到米的换算因子，精确值。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:19`

<a id="length-nmi_to_m"></a>

#### `NMI_TO_M`

```python
NMI_TO_M: float = 1852.0
```

国际海里到米的换算因子，精确值。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:21`

<a id="length-mile_to_m"></a>

#### `MILE_TO_M`

```python
MILE_TO_M: float = 1609.344
```

法定英里到米的换算因子，精确值。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:23`

<a id="length-km_to_m"></a>

#### `KM_TO_M`

```python
KM_TO_M: float = 1000.0
```

千米到米的换算因子。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:25`

<a id="length-ft_to_m"></a>

#### `ft_to_m`

```python
def ft_to_m(ft: Any) -> Any
```

英尺换算为米。

**参数**

| 名称            | 类型             | 默认值         | 说明       |
| --------------- | ---------------- | -------------- | ---------- |
| <code>ft</code> | <code>Any</code> | <code>—</code> | 英尺数值。 |

**返回**

| 类型             | 说明     |
| ---------------- | -------- |
| <code>Any</code> | 米数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:28`

<a id="length-m_to_ft"></a>

#### `m_to_ft`

```python
def m_to_ft(m: Any) -> Any
```

米换算为英尺。

**参数**

| 名称           | 类型             | 默认值         | 说明     |
| -------------- | ---------------- | -------------- | -------- |
| <code>m</code> | <code>Any</code> | <code>—</code> | 米数值。 |

**返回**

| 类型             | 说明       |
| ---------------- | ---------- |
| <code>Any</code> | 英尺数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:40`

<a id="length-in_to_m"></a>

#### `in_to_m`

```python
def in_to_m(inch: Any) -> Any
```

英寸换算为米。

**参数**

| 名称              | 类型             | 默认值         | 说明       |
| ----------------- | ---------------- | -------------- | ---------- |
| <code>inch</code> | <code>Any</code> | <code>—</code> | 英寸数值。 |

**返回**

| 类型             | 说明     |
| ---------------- | -------- |
| <code>Any</code> | 米数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:52`

<a id="length-nmi_to_m"></a>

#### `nmi_to_m`

```python
def nmi_to_m(nmi: Any) -> Any
```

海里换算为米。

**参数**

| 名称             | 类型             | 默认值         | 说明       |
| ---------------- | ---------------- | -------------- | ---------- |
| <code>nmi</code> | <code>Any</code> | <code>—</code> | 海里数值。 |

**返回**

| 类型             | 说明     |
| ---------------- | -------- |
| <code>Any</code> | 米数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:64`

<a id="length-m_to_nmi"></a>

#### `m_to_nmi`

```python
def m_to_nmi(m: Any) -> Any
```

米换算为海里。

**参数**

| 名称           | 类型             | 默认值         | 说明     |
| -------------- | ---------------- | -------------- | -------- |
| <code>m</code> | <code>Any</code> | <code>—</code> | 米数值。 |

**返回**

| 类型             | 说明       |
| ---------------- | ---------- |
| <code>Any</code> | 海里数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:76`

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:13`

<a id="speed"></a>

### `Speed`

```python
class Speed
```

速度单位换算。

<a id="speed-kts_to_mps"></a>

#### `KTS_TO_MPS`

```python
KTS_TO_MPS: float = 1852.0 / 3600.0
```

节到 m/s 的换算因子。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:93`

<a id="speed-fps_to_mps"></a>

#### `FPS_TO_MPS`

```python
FPS_TO_MPS: float = 0.3048
```

ft/s 到 m/s 的换算因子。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:95`

<a id="speed-kmh_to_mps"></a>

#### `KMH_TO_MPS`

```python
KMH_TO_MPS: float = 1000.0 / 3600.0
```

km/h 到 m/s 的换算因子。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:97`

<a id="speed-mph_to_mps"></a>

#### `MPH_TO_MPS`

```python
MPH_TO_MPS: float = 1609.344 / 3600.0
```

mph 到 m/s 的换算因子。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:99`

<a id="speed-kts_to_mps"></a>

#### `kts_to_mps`

```python
def kts_to_mps(kts: Any) -> Any
```

节换算为 m/s。

**参数**

| 名称             | 类型             | 默认值         | 说明     |
| ---------------- | ---------------- | -------------- | -------- |
| <code>kts</code> | <code>Any</code> | <code>—</code> | 节数值。 |

**返回**

| 类型             | 说明       |
| ---------------- | ---------- |
| <code>Any</code> | m/s 数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:102`

<a id="speed-mps_to_kts"></a>

#### `mps_to_kts`

```python
def mps_to_kts(mps: Any) -> Any
```

m/s 换算为节。

**参数**

| 名称             | 类型             | 默认值         | 说明       |
| ---------------- | ---------------- | -------------- | ---------- |
| <code>mps</code> | <code>Any</code> | <code>—</code> | m/s 数值。 |

**返回**

| 类型             | 说明     |
| ---------------- | -------- |
| <code>Any</code> | 节数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:114`

<a id="speed-fps_to_mps"></a>

#### `fps_to_mps`

```python
def fps_to_mps(fps: Any) -> Any
```

ft/s 换算为 m/s。

**参数**

| 名称             | 类型             | 默认值         | 说明        |
| ---------------- | ---------------- | -------------- | ----------- |
| <code>fps</code> | <code>Any</code> | <code>—</code> | ft/s 数值。 |

**返回**

| 类型             | 说明       |
| ---------------- | ---------- |
| <code>Any</code> | m/s 数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:126`

<a id="speed-mps_to_fps"></a>

#### `mps_to_fps`

```python
def mps_to_fps(mps: Any) -> Any
```

m/s 换算为 ft/s。

**参数**

| 名称             | 类型             | 默认值         | 说明       |
| ---------------- | ---------------- | -------------- | ---------- |
| <code>mps</code> | <code>Any</code> | <code>—</code> | m/s 数值。 |

**返回**

| 类型             | 说明        |
| ---------------- | ----------- |
| <code>Any</code> | ft/s 数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:138`

<a id="speed-kmh_to_mps"></a>

#### `kmh_to_mps`

```python
def kmh_to_mps(kmh: Any) -> Any
```

km/h 换算为 m/s。

**参数**

| 名称             | 类型             | 默认值         | 说明        |
| ---------------- | ---------------- | -------------- | ----------- |
| <code>kmh</code> | <code>Any</code> | <code>—</code> | km/h 数值。 |

**返回**

| 类型             | 说明       |
| ---------------- | ---------- |
| <code>Any</code> | m/s 数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:150`

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:89`

<a id="mass"></a>

### `Mass`

```python
class Mass
```

质量单位换算。

<a id="mass-slug_to_kg"></a>

#### `SLUG_TO_KG`

```python
SLUG_TO_KG: float = 14.5939029
```

斯勒格到 kg 的换算因子。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:167`

<a id="mass-lb_to_kg"></a>

#### `LB_TO_KG`

```python
LB_TO_KG: float = 0.45359237
```

磅质量 (lbm) 到 kg 的换算因子，精确值。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:169`

<a id="mass-slug_to_kg"></a>

#### `slug_to_kg`

```python
def slug_to_kg(slug: Any) -> Any
```

斯勒格换算为 kg。

**参数**

| 名称              | 类型             | 默认值         | 说明         |
| ----------------- | ---------------- | -------------- | ------------ |
| <code>slug</code> | <code>Any</code> | <code>—</code> | 斯勒格数值。 |

**返回**

| 类型             | 说明      |
| ---------------- | --------- |
| <code>Any</code> | kg 数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:172`

<a id="mass-kg_to_slug"></a>

#### `kg_to_slug`

```python
def kg_to_slug(kg: Any) -> Any
```

kg 换算为斯勒格。

**参数**

| 名称            | 类型             | 默认值         | 说明      |
| --------------- | ---------------- | -------------- | --------- |
| <code>kg</code> | <code>Any</code> | <code>—</code> | kg 数值。 |

**返回**

| 类型             | 说明         |
| ---------------- | ------------ |
| <code>Any</code> | 斯勒格数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:184`

<a id="mass-lbm_to_kg"></a>

#### `lbm_to_kg`

```python
def lbm_to_kg(lbm: Any) -> Any
```

磅质量 (lbm) 换算为 kg。

**参数**

| 名称             | 类型             | 默认值         | 说明         |
| ---------------- | ---------------- | -------------- | ------------ |
| <code>lbm</code> | <code>Any</code> | <code>—</code> | 磅质量数值。 |

**返回**

| 类型             | 说明      |
| ---------------- | --------- |
| <code>Any</code> | kg 数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:196`

<a id="mass-kg_to_lbm"></a>

#### `kg_to_lbm`

```python
def kg_to_lbm(kg: Any) -> Any
```

kg 换算为磅质量 (lbm)。

**参数**

| 名称            | 类型             | 默认值         | 说明      |
| --------------- | ---------------- | -------------- | --------- |
| <code>kg</code> | <code>Any</code> | <code>—</code> | kg 数值。 |

**返回**

| 类型             | 说明         |
| ---------------- | ------------ |
| <code>Any</code> | 磅质量数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:208`

<a id="mass-weight_lbs_to_mass_slugs"></a>

#### `weight_lbs_to_mass_slugs`

```python
def weight_lbs_to_mass_slugs(weight_lbs: Any) -> Any
```

以 lbf 计的重量换算为以 slug 计的质量。

按 `m [slug] = W [lbf] / g0` 计算，其中 `g0 = 32.1740485564 ft/s²`。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>weight_lbs</code> | <code>Any</code> | <code>—</code> | 以 lbf 计的重量数值。 |

**返回**

| 类型             | 说明              |
| ---------------- | ----------------- |
| <code>Any</code> | 质量数值 (slug)。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:220`

<a id="mass-weight_lbs_to_mass_kg"></a>

#### `weight_lbs_to_mass_kg`

```python
def weight_lbs_to_mass_kg(weight_lbs: Any) -> Any
```

以 lbf 计的重量换算为以 kg 计的质量。

采用航空常用约定：在标准重力下 1 lbf 重量对应 0.45359237 kg 质量。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>weight_lbs</code> | <code>Any</code> | <code>—</code> | 以 lbf 计的重量数值。 |

**返回**

| 类型             | 说明            |
| ---------------- | --------------- |
| <code>Any</code> | 质量数值 (kg)。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:234`

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:163`

<a id="force"></a>

### `Force`

```python
class Force
```

力单位换算。

<a id="force-lbf_to_n"></a>

#### `LBF_TO_N`

```python
LBF_TO_N: float = 4.4482216152605
```

磅力 (lbf) 到 N 的换算因子。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:253`

<a id="force-lbf_to_n"></a>

#### `lbf_to_n`

```python
def lbf_to_n(lbf: Any) -> Any
```

磅力 (lbf) 换算为 N。

**参数**

| 名称             | 类型             | 默认值         | 说明       |
| ---------------- | ---------------- | -------------- | ---------- |
| <code>lbf</code> | <code>Any</code> | <code>—</code> | 磅力数值。 |

**返回**

| 类型             | 说明     |
| ---------------- | -------- |
| <code>Any</code> | N 数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:256`

<a id="force-n_to_lbf"></a>

#### `n_to_lbf`

```python
def n_to_lbf(n: Any) -> Any
```

N 换算为磅力 (lbf)。

**参数**

| 名称           | 类型             | 默认值         | 说明     |
| -------------- | ---------------- | -------------- | -------- |
| <code>n</code> | <code>Any</code> | <code>—</code> | N 数值。 |

**返回**

| 类型             | 说明       |
| ---------------- | ---------- |
| <code>Any</code> | 磅力数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:268`

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:249`

<a id="moment"></a>

### `Moment`

```python
class Moment
```

力矩单位换算。

<a id="moment-lbf_ft_to_nm"></a>

#### `LBF_FT_TO_NM`

```python
LBF_FT_TO_NM: float = 1.3558179483314
```

磅力英尺 (lbf·ft) 到 N·m 的换算因子。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:285`

<a id="moment-lbf_ft_to_nm"></a>

#### `lbf_ft_to_nm`

```python
def lbf_ft_to_nm(lbf_ft: Any) -> Any
```

磅力英尺 (lbf·ft) 换算为 N·m。

**参数**

| 名称                | 类型             | 默认值         | 说明           |
| ------------------- | ---------------- | -------------- | -------------- |
| <code>lbf_ft</code> | <code>Any</code> | <code>—</code> | 磅力英尺数值。 |

**返回**

| 类型             | 说明       |
| ---------------- | ---------- |
| <code>Any</code> | N·m 数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:288`

<a id="moment-nm_to_lbf_ft"></a>

#### `nm_to_lbf_ft`

```python
def nm_to_lbf_ft(nm: Any) -> Any
```

N·m 换算为磅力英尺 (lbf·ft)。

**参数**

| 名称            | 类型             | 默认值         | 说明       |
| --------------- | ---------------- | -------------- | ---------- |
| <code>nm</code> | <code>Any</code> | <code>—</code> | N·m 数值。 |

**返回**

| 类型             | 说明           |
| ---------------- | -------------- |
| <code>Any</code> | 磅力英尺数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:300`

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:281`

<a id="inertia"></a>

### `Inertia`

```python
class Inertia
```

转动惯量单位换算。

<a id="inertia-slug_ft2_to_kg_m2"></a>

#### `SLUG_FT2_TO_KG_M2`

```python
SLUG_FT2_TO_KG_M2: float = 1.3558179483314
```

slug·ft² 到 kg·m² 的换算因子。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:317`

<a id="inertia-slug_ft2_to_kg_m2"></a>

#### `slug_ft2_to_kg_m2`

```python
def slug_ft2_to_kg_m2(slug_ft2: Any) -> Any
```

slug·ft² 换算为 kg·m²。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>slug_ft2</code> | <code>Any</code> | <code>—</code> | 以 slug·ft² 计的转动惯量数值。 |

**返回**

| 类型             | 说明                        |
| ---------------- | --------------------------- |
| <code>Any</code> | 以 kg·m² 计的转动惯量数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:320`

<a id="inertia-kg_m2_to_slug_ft2"></a>

#### `kg_m2_to_slug_ft2`

```python
def kg_m2_to_slug_ft2(kg_m2: Any) -> Any
```

kg·m² 换算为 slug·ft²。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>kg_m2</code> | <code>Any</code> | <code>—</code> | 以 kg·m² 计的转动惯量数值。 |

**返回**

| 类型             | 说明                           |
| ---------------- | ------------------------------ |
| <code>Any</code> | 以 slug·ft² 计的转动惯量数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:332`

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:313`

<a id="pressure"></a>

### `Pressure`

```python
class Pressure
```

压力单位换算。

<a id="pressure-psf_to_pa"></a>

#### `PSF_TO_PA`

```python
PSF_TO_PA: float = 47.8802589
```

psf 到 Pa 的换算因子。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:349`

<a id="pressure-psi_to_pa"></a>

#### `PSI_TO_PA`

```python
PSI_TO_PA: float = 6894.75729
```

psi 到 Pa 的换算因子。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:351`

<a id="pressure-inhg_to_pa"></a>

#### `INHG_TO_PA`

```python
INHG_TO_PA: float = 3386.38867
```

英寸汞柱 (inHg) 到 Pa 的换算因子。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:353`

<a id="pressure-hpa_to_pa"></a>

#### `HPA_TO_PA`

```python
HPA_TO_PA: float = 100.0
```

百帕 (hPa) 到 Pa 的换算因子。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:355`

<a id="pressure-atm_to_pa"></a>

#### `ATM_TO_PA`

```python
ATM_TO_PA: float = 101325.0
```

标准大气压到 Pa 的换算因子。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:357`

<a id="pressure-psf_to_pa"></a>

#### `psf_to_pa`

```python
def psf_to_pa(psf: Any) -> Any
```

psf 换算为 Pa。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>psf</code> | <code>Any</code> | <code>—</code> | 以 lb/ft² 计的压力数值。 |

**返回**

| 类型             | 说明      |
| ---------------- | --------- |
| <code>Any</code> | Pa 数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:360`

<a id="pressure-pa_to_psf"></a>

#### `pa_to_psf`

```python
def pa_to_psf(pa: Any) -> Any
```

Pa 换算为 psf。

**参数**

| 名称            | 类型             | 默认值         | 说明      |
| --------------- | ---------------- | -------------- | --------- |
| <code>pa</code> | <code>Any</code> | <code>—</code> | Pa 数值。 |

**返回**

| 类型             | 说明                     |
| ---------------- | ------------------------ |
| <code>Any</code> | 以 lb/ft² 计的压力数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:372`

<a id="pressure-inhg_to_pa"></a>

#### `inhg_to_pa`

```python
def inhg_to_pa(inhg: Any) -> Any
```

英寸汞柱 (inHg) 换算为 Pa。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>inhg</code> | <code>Any</code> | <code>—</code> | 以 inHg 计的压力数值。 |

**返回**

| 类型             | 说明      |
| ---------------- | --------- |
| <code>Any</code> | Pa 数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:384`

<a id="pressure-pa_to_inhg"></a>

#### `pa_to_inhg`

```python
def pa_to_inhg(pa: Any) -> Any
```

Pa 换算为英寸汞柱 (inHg)。

**参数**

| 名称            | 类型             | 默认值         | 说明      |
| --------------- | ---------------- | -------------- | --------- |
| <code>pa</code> | <code>Any</code> | <code>—</code> | Pa 数值。 |

**返回**

| 类型             | 说明                   |
| ---------------- | ---------------------- |
| <code>Any</code> | 以 inHg 计的压力数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:396`

<a id="pressure-psi_to_pa"></a>

#### `psi_to_pa`

```python
def psi_to_pa(psi: Any) -> Any
```

psi 换算为 Pa。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>psi</code> | <code>Any</code> | <code>—</code> | 以 lb/in² 计的压力数值。 |

**返回**

| 类型             | 说明      |
| ---------------- | --------- |
| <code>Any</code> | Pa 数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:408`

<a id="pressure-pa_to_psi"></a>

#### `pa_to_psi`

```python
def pa_to_psi(pa: Any) -> Any
```

Pa 换算为 psi。

**参数**

| 名称            | 类型             | 默认值         | 说明      |
| --------------- | ---------------- | -------------- | --------- |
| <code>pa</code> | <code>Any</code> | <code>—</code> | Pa 数值。 |

**返回**

| 类型             | 说明                     |
| ---------------- | ------------------------ |
| <code>Any</code> | 以 lb/in² 计的压力数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:420`

<a id="pressure-atm_to_pa"></a>

#### `atm_to_pa`

```python
def atm_to_pa(atm: Any) -> Any
```

标准大气压换算为 Pa。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>atm</code> | <code>Any</code> | <code>—</code> | 以标准大气压计的数值。 |

**返回**

| 类型             | 说明      |
| ---------------- | --------- |
| <code>Any</code> | Pa 数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:432`

<a id="pressure-pa_to_atm"></a>

#### `pa_to_atm`

```python
def pa_to_atm(pa: Any) -> Any
```

Pa 换算为标准大气压。

**参数**

| 名称            | 类型             | 默认值         | 说明      |
| --------------- | ---------------- | -------------- | --------- |
| <code>pa</code> | <code>Any</code> | <code>—</code> | Pa 数值。 |

**返回**

| 类型             | 说明                   |
| ---------------- | ---------------------- |
| <code>Any</code> | 以标准大气压计的数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:444`

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:345`

<a id="temperature"></a>

### `Temperature`

```python
class Temperature
```

温度单位换算，以开尔文为 SI 基准。

<a id="temperature-celsius_to_kelvin"></a>

#### `celsius_to_kelvin`

```python
def celsius_to_kelvin(c: Any) -> Any
```

摄氏度换算为开尔文。

**参数**

| 名称           | 类型             | 默认值         | 说明         |
| -------------- | ---------------- | -------------- | ------------ |
| <code>c</code> | <code>Any</code> | <code>—</code> | 摄氏度数值。 |

**返回**

| 类型             | 说明         |
| ---------------- | ------------ |
| <code>Any</code> | 开尔文数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:460`

<a id="temperature-kelvin_to_celsius"></a>

#### `kelvin_to_celsius`

```python
def kelvin_to_celsius(k: Any) -> Any
```

开尔文换算为摄氏度。

**参数**

| 名称           | 类型             | 默认值         | 说明         |
| -------------- | ---------------- | -------------- | ------------ |
| <code>k</code> | <code>Any</code> | <code>—</code> | 开尔文数值。 |

**返回**

| 类型             | 说明         |
| ---------------- | ------------ |
| <code>Any</code> | 摄氏度数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:472`

<a id="temperature-fahrenheit_to_kelvin"></a>

#### `fahrenheit_to_kelvin`

```python
def fahrenheit_to_kelvin(f: Any) -> Any
```

华氏度换算为开尔文。

**参数**

| 名称           | 类型             | 默认值         | 说明         |
| -------------- | ---------------- | -------------- | ------------ |
| <code>f</code> | <code>Any</code> | <code>—</code> | 华氏度数值。 |

**返回**

| 类型             | 说明         |
| ---------------- | ------------ |
| <code>Any</code> | 开尔文数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:484`

<a id="temperature-kelvin_to_fahrenheit"></a>

#### `kelvin_to_fahrenheit`

```python
def kelvin_to_fahrenheit(k: Any) -> Any
```

开尔文换算为华氏度。

**参数**

| 名称           | 类型             | 默认值         | 说明         |
| -------------- | ---------------- | -------------- | ------------ |
| <code>k</code> | <code>Any</code> | <code>—</code> | 开尔文数值。 |

**返回**

| 类型             | 说明         |
| ---------------- | ------------ |
| <code>Any</code> | 华氏度数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:496`

<a id="temperature-rankine_to_kelvin"></a>

#### `rankine_to_kelvin`

```python
def rankine_to_kelvin(r: Any) -> Any
```

兰氏度换算为开尔文。

**参数**

| 名称           | 类型             | 默认值         | 说明         |
| -------------- | ---------------- | -------------- | ------------ |
| <code>r</code> | <code>Any</code> | <code>—</code> | 兰氏度数值。 |

**返回**

| 类型             | 说明         |
| ---------------- | ------------ |
| <code>Any</code> | 开尔文数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:508`

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:457`

<a id="angle"></a>

### `Angle`

```python
class Angle
```

角度单位换算。

> [!NOTE]
>
> `@fr.block` 内的向量化运算优先使用 `fr.math.radians` 与 `fr.math.degrees`；本类适合独立的常数换算。

<a id="angle-deg_to_rad"></a>

#### `DEG_TO_RAD`

```python
DEG_TO_RAD: float = 0.017453292519943295
```

度到弧度的换算因子，即 π/180。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:529`

<a id="angle-rad_to_deg"></a>

#### `RAD_TO_DEG`

```python
RAD_TO_DEG: float = 57.29577951308232
```

弧度到度的换算因子，即 180/π。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:531`

<a id="angle-deg_to_rad"></a>

#### `deg_to_rad`

```python
def deg_to_rad(deg: Any) -> Any
```

度换算为弧度。

**参数**

| 名称             | 类型             | 默认值         | 说明     |
| ---------------- | ---------------- | -------------- | -------- |
| <code>deg</code> | <code>Any</code> | <code>—</code> | 度数值。 |

**返回**

| 类型             | 说明       |
| ---------------- | ---------- |
| <code>Any</code> | 弧度数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:534`

<a id="angle-rad_to_deg"></a>

#### `rad_to_deg`

```python
def rad_to_deg(rad: Any) -> Any
```

弧度换算为度。

**参数**

| 名称             | 类型             | 默认值         | 说明       |
| ---------------- | ---------------- | -------------- | ---------- |
| <code>rad</code> | <code>Any</code> | <code>—</code> | 弧度数值。 |

**返回**

| 类型             | 说明     |
| ---------------- | -------- |
| <code>Any</code> | 度数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:546`

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:521`
