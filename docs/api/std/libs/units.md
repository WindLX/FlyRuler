# fly_ruler_std.libs.units

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

FlyRuler 标准单位换算库。

换算因子取自 NIST / ISO 定义。本模块是“对外 SI”约定的显式例外：函数在英制与 SI 单位之间做显式换算，输入与输出单位由函数名给出。

Python int/float 返回 float；普通实数 Sequence（含规则嵌套序列）返回 float64 NumPy 数组。已有数值数组和 Signal 使用原生算术，保留后端、形状及微分/符号语义，dtype 服从原生类型提升，不做原地修改。序列中不接受字符串、符号值或混合后端对象；含 Signal 的序列先显式构造成 fr.math.vector/matrix。温度方法转换绝对温度，不转换温差。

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

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:49`

<a id="length-in_to_m"></a>

#### `IN_TO_M`

```python
IN_TO_M: float = 0.0254
```

英寸到米的换算因子，精确值。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:51`

<a id="length-nmi_to_m"></a>

#### `NMI_TO_M`

```python
NMI_TO_M: float = 1852.0
```

国际海里到米的换算因子，精确值。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:53`

<a id="length-mile_to_m"></a>

#### `MILE_TO_M`

```python
MILE_TO_M: float = 1609.344
```

法定英里到米的换算因子，精确值。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:55`

<a id="length-km_to_m"></a>

#### `KM_TO_M`

```python
KM_TO_M: float = 1000.0
```

千米到米的换算因子。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:57`

<a id="length-ft_to_m"></a>

#### `ft_to_m`

**重载**

| 调用形式                                      | 返回类型                |
| --------------------------------------------- | ----------------------- |
| <code>ft_to_m(ft: float)</code>               | <code>float</code>      |
| <code>ft_to_m(ft: RealSequence)</code>        | <code>NumpyArray</code> |
| <code>ft_to_m(ft: SupportsMultiply[R])</code> | <code>R</code>          |

英尺换算为米。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>ft</code> | <code>float \| RealSequence \| SupportsMultiply[R]</code> | <code>—</code> | 英尺数值。 |

**返回**

| 类型                                  | 说明     |
| ------------------------------------- | -------- |
| <code>float \| NumpyArray \| R</code> | 米数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:72`

<a id="length-m_to_ft"></a>

#### `m_to_ft`

**重载**

| 调用形式                                   | 返回类型                |
| ------------------------------------------ | ----------------------- |
| <code>m_to_ft(m: float)</code>             | <code>float</code>      |
| <code>m_to_ft(m: RealSequence)</code>      | <code>NumpyArray</code> |
| <code>m_to_ft(m: SupportsDivide[R])</code> | <code>R</code>          |

米换算为英尺。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>m</code> | <code>float \| RealSequence \| SupportsDivide[R]</code> | <code>—</code> | 米数值。 |

**返回**

| 类型                                  | 说明       |
| ------------------------------------- | ---------- |
| <code>float \| NumpyArray \| R</code> | 英尺数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:98`

<a id="length-in_to_m"></a>

#### `in_to_m`

**重载**

| 调用形式                                        | 返回类型                |
| ----------------------------------------------- | ----------------------- |
| <code>in_to_m(inch: float)</code>               | <code>float</code>      |
| <code>in_to_m(inch: RealSequence)</code>        | <code>NumpyArray</code> |
| <code>in_to_m(inch: SupportsMultiply[R])</code> | <code>R</code>          |

英寸换算为米。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>inch</code> | <code>float \| RealSequence \| SupportsMultiply[R]</code> | <code>—</code> | 英寸数值。 |

**返回**

| 类型                                  | 说明     |
| ------------------------------------- | -------- |
| <code>float \| NumpyArray \| R</code> | 米数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:124`

<a id="length-nmi_to_m"></a>

#### `nmi_to_m`

**重载**

| 调用形式                                        | 返回类型                |
| ----------------------------------------------- | ----------------------- |
| <code>nmi_to_m(nmi: float)</code>               | <code>float</code>      |
| <code>nmi_to_m(nmi: RealSequence)</code>        | <code>NumpyArray</code> |
| <code>nmi_to_m(nmi: SupportsMultiply[R])</code> | <code>R</code>          |

海里换算为米。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>nmi</code> | <code>float \| RealSequence \| SupportsMultiply[R]</code> | <code>—</code> | 海里数值。 |

**返回**

| 类型                                  | 说明     |
| ------------------------------------- | -------- |
| <code>float \| NumpyArray \| R</code> | 米数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:150`

<a id="length-m_to_nmi"></a>

#### `m_to_nmi`

**重载**

| 调用形式                                    | 返回类型                |
| ------------------------------------------- | ----------------------- |
| <code>m_to_nmi(m: float)</code>             | <code>float</code>      |
| <code>m_to_nmi(m: RealSequence)</code>      | <code>NumpyArray</code> |
| <code>m_to_nmi(m: SupportsDivide[R])</code> | <code>R</code>          |

米换算为海里。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>m</code> | <code>float \| RealSequence \| SupportsDivide[R]</code> | <code>—</code> | 米数值。 |

**返回**

| 类型                                  | 说明       |
| ------------------------------------- | ---------- |
| <code>float \| NumpyArray \| R</code> | 海里数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:176`

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:45`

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

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:195`

<a id="speed-fps_to_mps"></a>

#### `FPS_TO_MPS`

```python
FPS_TO_MPS: float = 0.3048
```

ft/s 到 m/s 的换算因子。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:197`

<a id="speed-kmh_to_mps"></a>

#### `KMH_TO_MPS`

```python
KMH_TO_MPS: float = 1000.0 / 3600.0
```

km/h 到 m/s 的换算因子。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:199`

<a id="speed-mph_to_mps"></a>

#### `MPH_TO_MPS`

```python
MPH_TO_MPS: float = 1609.344 / 3600.0
```

mph 到 m/s 的换算因子。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:201`

<a id="speed-kts_to_mps"></a>

#### `kts_to_mps`

**重载**

| 调用形式                                          | 返回类型                |
| ------------------------------------------------- | ----------------------- |
| <code>kts_to_mps(kts: float)</code>               | <code>float</code>      |
| <code>kts_to_mps(kts: RealSequence)</code>        | <code>NumpyArray</code> |
| <code>kts_to_mps(kts: SupportsMultiply[R])</code> | <code>R</code>          |

节换算为 m/s。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>kts</code> | <code>float \| RealSequence \| SupportsMultiply[R]</code> | <code>—</code> | 节数值。 |

**返回**

| 类型                                  | 说明       |
| ------------------------------------- | ---------- |
| <code>float \| NumpyArray \| R</code> | m/s 数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:216`

<a id="speed-mps_to_kts"></a>

#### `mps_to_kts`

**重载**

| 调用形式                                        | 返回类型                |
| ----------------------------------------------- | ----------------------- |
| <code>mps_to_kts(mps: float)</code>             | <code>float</code>      |
| <code>mps_to_kts(mps: RealSequence)</code>      | <code>NumpyArray</code> |
| <code>mps_to_kts(mps: SupportsDivide[R])</code> | <code>R</code>          |

m/s 换算为节。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>mps</code> | <code>float \| RealSequence \| SupportsDivide[R]</code> | <code>—</code> | m/s 数值。 |

**返回**

| 类型                                  | 说明     |
| ------------------------------------- | -------- |
| <code>float \| NumpyArray \| R</code> | 节数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:242`

<a id="speed-fps_to_mps"></a>

#### `fps_to_mps`

**重载**

| 调用形式                                          | 返回类型                |
| ------------------------------------------------- | ----------------------- |
| <code>fps_to_mps(fps: float)</code>               | <code>float</code>      |
| <code>fps_to_mps(fps: RealSequence)</code>        | <code>NumpyArray</code> |
| <code>fps_to_mps(fps: SupportsMultiply[R])</code> | <code>R</code>          |

ft/s 换算为 m/s。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>fps</code> | <code>float \| RealSequence \| SupportsMultiply[R]</code> | <code>—</code> | ft/s 数值。 |

**返回**

| 类型                                  | 说明       |
| ------------------------------------- | ---------- |
| <code>float \| NumpyArray \| R</code> | m/s 数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:268`

<a id="speed-mps_to_fps"></a>

#### `mps_to_fps`

**重载**

| 调用形式                                        | 返回类型                |
| ----------------------------------------------- | ----------------------- |
| <code>mps_to_fps(mps: float)</code>             | <code>float</code>      |
| <code>mps_to_fps(mps: RealSequence)</code>      | <code>NumpyArray</code> |
| <code>mps_to_fps(mps: SupportsDivide[R])</code> | <code>R</code>          |

m/s 换算为 ft/s。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>mps</code> | <code>float \| RealSequence \| SupportsDivide[R]</code> | <code>—</code> | m/s 数值。 |

**返回**

| 类型                                  | 说明        |
| ------------------------------------- | ----------- |
| <code>float \| NumpyArray \| R</code> | ft/s 数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:294`

<a id="speed-kmh_to_mps"></a>

#### `kmh_to_mps`

**重载**

| 调用形式                                          | 返回类型                |
| ------------------------------------------------- | ----------------------- |
| <code>kmh_to_mps(kmh: float)</code>               | <code>float</code>      |
| <code>kmh_to_mps(kmh: RealSequence)</code>        | <code>NumpyArray</code> |
| <code>kmh_to_mps(kmh: SupportsMultiply[R])</code> | <code>R</code>          |

km/h 换算为 m/s。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>kmh</code> | <code>float \| RealSequence \| SupportsMultiply[R]</code> | <code>—</code> | km/h 数值。 |

**返回**

| 类型                                  | 说明       |
| ------------------------------------- | ---------- |
| <code>float \| NumpyArray \| R</code> | m/s 数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:320`

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:191`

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

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:339`

<a id="mass-lb_to_kg"></a>

#### `LB_TO_KG`

```python
LB_TO_KG: float = 0.45359237
```

磅质量 (lbm) 到 kg 的换算因子，精确值。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:341`

<a id="mass-slug_to_kg"></a>

#### `slug_to_kg`

**重载**

| 调用形式                                           | 返回类型                |
| -------------------------------------------------- | ----------------------- |
| <code>slug_to_kg(slug: float)</code>               | <code>float</code>      |
| <code>slug_to_kg(slug: RealSequence)</code>        | <code>NumpyArray</code> |
| <code>slug_to_kg(slug: SupportsMultiply[R])</code> | <code>R</code>          |

斯勒格换算为 kg。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>slug</code> | <code>float \| RealSequence \| SupportsMultiply[R]</code> | <code>—</code> | 斯勒格数值。 |

**返回**

| 类型                                  | 说明      |
| ------------------------------------- | --------- |
| <code>float \| NumpyArray \| R</code> | kg 数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:356`

<a id="mass-kg_to_slug"></a>

#### `kg_to_slug`

**重载**

| 调用形式                                       | 返回类型                |
| ---------------------------------------------- | ----------------------- |
| <code>kg_to_slug(kg: float)</code>             | <code>float</code>      |
| <code>kg_to_slug(kg: RealSequence)</code>      | <code>NumpyArray</code> |
| <code>kg_to_slug(kg: SupportsDivide[R])</code> | <code>R</code>          |

kg 换算为斯勒格。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>kg</code> | <code>float \| RealSequence \| SupportsDivide[R]</code> | <code>—</code> | kg 数值。 |

**返回**

| 类型                                  | 说明         |
| ------------------------------------- | ------------ |
| <code>float \| NumpyArray \| R</code> | 斯勒格数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:382`

<a id="mass-lbm_to_kg"></a>

#### `lbm_to_kg`

**重载**

| 调用形式                                         | 返回类型                |
| ------------------------------------------------ | ----------------------- |
| <code>lbm_to_kg(lbm: float)</code>               | <code>float</code>      |
| <code>lbm_to_kg(lbm: RealSequence)</code>        | <code>NumpyArray</code> |
| <code>lbm_to_kg(lbm: SupportsMultiply[R])</code> | <code>R</code>          |

磅质量 (lbm) 换算为 kg。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>lbm</code> | <code>float \| RealSequence \| SupportsMultiply[R]</code> | <code>—</code> | 磅质量数值。 |

**返回**

| 类型                                  | 说明      |
| ------------------------------------- | --------- |
| <code>float \| NumpyArray \| R</code> | kg 数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:408`

<a id="mass-kg_to_lbm"></a>

#### `kg_to_lbm`

**重载**

| 调用形式                                      | 返回类型                |
| --------------------------------------------- | ----------------------- |
| <code>kg_to_lbm(kg: float)</code>             | <code>float</code>      |
| <code>kg_to_lbm(kg: RealSequence)</code>      | <code>NumpyArray</code> |
| <code>kg_to_lbm(kg: SupportsDivide[R])</code> | <code>R</code>          |

kg 换算为磅质量 (lbm)。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>kg</code> | <code>float \| RealSequence \| SupportsDivide[R]</code> | <code>—</code> | kg 数值。 |

**返回**

| 类型                                  | 说明         |
| ------------------------------------- | ------------ |
| <code>float \| NumpyArray \| R</code> | 磅质量数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:434`

<a id="mass-weight_lbs_to_mass_slugs"></a>

#### `weight_lbs_to_mass_slugs`

**重载**

| 调用形式 | 返回类型 |
| --- | --- |
| <code>weight_lbs_to_mass_slugs(weight_lbs: float)</code> | <code>float</code> |
| <code>weight_lbs_to_mass_slugs(weight_lbs: RealSequence)</code> | <code>NumpyArray</code> |
| <code>weight_lbs_to_mass_slugs(weight_lbs: SupportsDivide[R])</code> | <code>R</code> |

以 lbf 计的重量换算为以 slug 计的质量。

按 `m [slug] = W [lbf] / g0` 计算，其中 `g0 = 32.1740485564 ft/s²`。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>weight_lbs</code> | <code>float \| RealSequence \| SupportsDivide[R]</code> | <code>—</code> | 以 lbf 计的重量数值。 |

**返回**

| 类型                                  | 说明              |
| ------------------------------------- | ----------------- |
| <code>float \| NumpyArray \| R</code> | 质量数值 (slug)。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:460`

<a id="mass-weight_lbs_to_mass_kg"></a>

#### `weight_lbs_to_mass_kg`

**重载**

| 调用形式 | 返回类型 |
| --- | --- |
| <code>weight_lbs_to_mass_kg(weight_lbs: float)</code> | <code>float</code> |
| <code>weight_lbs_to_mass_kg(weight_lbs: RealSequence)</code> | <code>NumpyArray</code> |
| <code>weight_lbs_to_mass_kg(weight_lbs: SupportsMultiply[R])</code> | <code>R</code> |

以 lbf 计的重量换算为以 kg 计的质量。

采用航空常用约定：在标准重力下 1 lbf 重量对应 0.45359237 kg 质量。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>weight_lbs</code> | <code>float \| RealSequence \| SupportsMultiply[R]</code> | <code>—</code> | 以 lbf 计的重量数值。 |

**返回**

| 类型                                  | 说明            |
| ------------------------------------- | --------------- |
| <code>float \| NumpyArray \| R</code> | 质量数值 (kg)。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:488`

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:335`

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

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:509`

<a id="force-lbf_to_n"></a>

#### `lbf_to_n`

**重载**

| 调用形式                                        | 返回类型                |
| ----------------------------------------------- | ----------------------- |
| <code>lbf_to_n(lbf: float)</code>               | <code>float</code>      |
| <code>lbf_to_n(lbf: RealSequence)</code>        | <code>NumpyArray</code> |
| <code>lbf_to_n(lbf: SupportsMultiply[R])</code> | <code>R</code>          |

磅力 (lbf) 换算为 N。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>lbf</code> | <code>float \| RealSequence \| SupportsMultiply[R]</code> | <code>—</code> | 磅力数值。 |

**返回**

| 类型                                  | 说明     |
| ------------------------------------- | -------- |
| <code>float \| NumpyArray \| R</code> | N 数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:524`

<a id="force-n_to_lbf"></a>

#### `n_to_lbf`

**重载**

| 调用形式                                    | 返回类型                |
| ------------------------------------------- | ----------------------- |
| <code>n_to_lbf(n: float)</code>             | <code>float</code>      |
| <code>n_to_lbf(n: RealSequence)</code>      | <code>NumpyArray</code> |
| <code>n_to_lbf(n: SupportsDivide[R])</code> | <code>R</code>          |

N 换算为磅力 (lbf)。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>n</code> | <code>float \| RealSequence \| SupportsDivide[R]</code> | <code>—</code> | N 数值。 |

**返回**

| 类型                                  | 说明       |
| ------------------------------------- | ---------- |
| <code>float \| NumpyArray \| R</code> | 磅力数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:550`

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:505`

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

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:569`

<a id="moment-lbf_ft_to_nm"></a>

#### `lbf_ft_to_nm`

**重载**

| 调用形式 | 返回类型 |
| --- | --- |
| <code>lbf_ft_to_nm(lbf_ft: float)</code> | <code>float</code> |
| <code>lbf_ft_to_nm(lbf_ft: RealSequence)</code> | <code>NumpyArray</code> |
| <code>lbf_ft_to_nm(lbf_ft: SupportsMultiply[R])</code> | <code>R</code> |

磅力英尺 (lbf·ft) 换算为 N·m。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>lbf_ft</code> | <code>float \| RealSequence \| SupportsMultiply[R]</code> | <code>—</code> | 磅力英尺数值。 |

**返回**

| 类型                                  | 说明       |
| ------------------------------------- | ---------- |
| <code>float \| NumpyArray \| R</code> | N·m 数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:584`

<a id="moment-nm_to_lbf_ft"></a>

#### `nm_to_lbf_ft`

**重载**

| 调用形式                                         | 返回类型                |
| ------------------------------------------------ | ----------------------- |
| <code>nm_to_lbf_ft(nm: float)</code>             | <code>float</code>      |
| <code>nm_to_lbf_ft(nm: RealSequence)</code>      | <code>NumpyArray</code> |
| <code>nm_to_lbf_ft(nm: SupportsDivide[R])</code> | <code>R</code>          |

N·m 换算为磅力英尺 (lbf·ft)。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>nm</code> | <code>float \| RealSequence \| SupportsDivide[R]</code> | <code>—</code> | N·m 数值。 |

**返回**

| 类型                                  | 说明           |
| ------------------------------------- | -------------- |
| <code>float \| NumpyArray \| R</code> | 磅力英尺数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:610`

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:565`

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

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:629`

<a id="inertia-slug_ft2_to_kg_m2"></a>

#### `slug_ft2_to_kg_m2`

**重载**

| 调用形式 | 返回类型 |
| --- | --- |
| <code>slug_ft2_to_kg_m2(slug_ft2: float)</code> | <code>float</code> |
| <code>slug_ft2_to_kg_m2(slug_ft2: RealSequence)</code> | <code>NumpyArray</code> |
| <code>slug_ft2_to_kg_m2(slug_ft2: SupportsMultiply[R])</code> | <code>R</code> |

slug·ft² 换算为 kg·m²。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>slug_ft2</code> | <code>float \| RealSequence \| SupportsMultiply[R]</code> | <code>—</code> | 以 slug·ft² 计的转动惯量数值。 |

**返回**

| 类型                                  | 说明                        |
| ------------------------------------- | --------------------------- |
| <code>float \| NumpyArray \| R</code> | 以 kg·m² 计的转动惯量数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:644`

<a id="inertia-kg_m2_to_slug_ft2"></a>

#### `kg_m2_to_slug_ft2`

**重载**

| 调用形式 | 返回类型 |
| --- | --- |
| <code>kg_m2_to_slug_ft2(kg_m2: float)</code> | <code>float</code> |
| <code>kg_m2_to_slug_ft2(kg_m2: RealSequence)</code> | <code>NumpyArray</code> |
| <code>kg_m2_to_slug_ft2(kg_m2: SupportsDivide[R])</code> | <code>R</code> |

kg·m² 换算为 slug·ft²。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>kg_m2</code> | <code>float \| RealSequence \| SupportsDivide[R]</code> | <code>—</code> | 以 kg·m² 计的转动惯量数值。 |

**返回**

| 类型                                  | 说明                           |
| ------------------------------------- | ------------------------------ |
| <code>float \| NumpyArray \| R</code> | 以 slug·ft² 计的转动惯量数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:670`

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:625`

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

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:689`

<a id="pressure-psi_to_pa"></a>

#### `PSI_TO_PA`

```python
PSI_TO_PA: float = 6894.75729
```

psi 到 Pa 的换算因子。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:691`

<a id="pressure-inhg_to_pa"></a>

#### `INHG_TO_PA`

```python
INHG_TO_PA: float = 3386.38867
```

英寸汞柱 (inHg) 到 Pa 的换算因子。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:693`

<a id="pressure-hpa_to_pa"></a>

#### `HPA_TO_PA`

```python
HPA_TO_PA: float = 100.0
```

百帕 (hPa) 到 Pa 的换算因子。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:695`

<a id="pressure-atm_to_pa"></a>

#### `ATM_TO_PA`

```python
ATM_TO_PA: float = 101325.0
```

标准大气压到 Pa 的换算因子。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:697`

<a id="pressure-psf_to_pa"></a>

#### `psf_to_pa`

**重载**

| 调用形式                                         | 返回类型                |
| ------------------------------------------------ | ----------------------- |
| <code>psf_to_pa(psf: float)</code>               | <code>float</code>      |
| <code>psf_to_pa(psf: RealSequence)</code>        | <code>NumpyArray</code> |
| <code>psf_to_pa(psf: SupportsMultiply[R])</code> | <code>R</code>          |

psf 换算为 Pa。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>psf</code> | <code>float \| RealSequence \| SupportsMultiply[R]</code> | <code>—</code> | 以 lb/ft² 计的压力数值。 |

**返回**

| 类型                                  | 说明      |
| ------------------------------------- | --------- |
| <code>float \| NumpyArray \| R</code> | Pa 数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:712`

<a id="pressure-pa_to_psf"></a>

#### `pa_to_psf`

**重载**

| 调用形式                                      | 返回类型                |
| --------------------------------------------- | ----------------------- |
| <code>pa_to_psf(pa: float)</code>             | <code>float</code>      |
| <code>pa_to_psf(pa: RealSequence)</code>      | <code>NumpyArray</code> |
| <code>pa_to_psf(pa: SupportsDivide[R])</code> | <code>R</code>          |

Pa 换算为 psf。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>pa</code> | <code>float \| RealSequence \| SupportsDivide[R]</code> | <code>—</code> | Pa 数值。 |

**返回**

| 类型                                  | 说明                     |
| ------------------------------------- | ------------------------ |
| <code>float \| NumpyArray \| R</code> | 以 lb/ft² 计的压力数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:738`

<a id="pressure-inhg_to_pa"></a>

#### `inhg_to_pa`

**重载**

| 调用形式                                           | 返回类型                |
| -------------------------------------------------- | ----------------------- |
| <code>inhg_to_pa(inhg: float)</code>               | <code>float</code>      |
| <code>inhg_to_pa(inhg: RealSequence)</code>        | <code>NumpyArray</code> |
| <code>inhg_to_pa(inhg: SupportsMultiply[R])</code> | <code>R</code>          |

英寸汞柱 (inHg) 换算为 Pa。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>inhg</code> | <code>float \| RealSequence \| SupportsMultiply[R]</code> | <code>—</code> | 以 inHg 计的压力数值。 |

**返回**

| 类型                                  | 说明      |
| ------------------------------------- | --------- |
| <code>float \| NumpyArray \| R</code> | Pa 数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:764`

<a id="pressure-pa_to_inhg"></a>

#### `pa_to_inhg`

**重载**

| 调用形式                                       | 返回类型                |
| ---------------------------------------------- | ----------------------- |
| <code>pa_to_inhg(pa: float)</code>             | <code>float</code>      |
| <code>pa_to_inhg(pa: RealSequence)</code>      | <code>NumpyArray</code> |
| <code>pa_to_inhg(pa: SupportsDivide[R])</code> | <code>R</code>          |

Pa 换算为英寸汞柱 (inHg)。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>pa</code> | <code>float \| RealSequence \| SupportsDivide[R]</code> | <code>—</code> | Pa 数值。 |

**返回**

| 类型                                  | 说明                   |
| ------------------------------------- | ---------------------- |
| <code>float \| NumpyArray \| R</code> | 以 inHg 计的压力数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:790`

<a id="pressure-psi_to_pa"></a>

#### `psi_to_pa`

**重载**

| 调用形式                                         | 返回类型                |
| ------------------------------------------------ | ----------------------- |
| <code>psi_to_pa(psi: float)</code>               | <code>float</code>      |
| <code>psi_to_pa(psi: RealSequence)</code>        | <code>NumpyArray</code> |
| <code>psi_to_pa(psi: SupportsMultiply[R])</code> | <code>R</code>          |

psi 换算为 Pa。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>psi</code> | <code>float \| RealSequence \| SupportsMultiply[R]</code> | <code>—</code> | 以 lb/in² 计的压力数值。 |

**返回**

| 类型                                  | 说明      |
| ------------------------------------- | --------- |
| <code>float \| NumpyArray \| R</code> | Pa 数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:816`

<a id="pressure-pa_to_psi"></a>

#### `pa_to_psi`

**重载**

| 调用形式                                      | 返回类型                |
| --------------------------------------------- | ----------------------- |
| <code>pa_to_psi(pa: float)</code>             | <code>float</code>      |
| <code>pa_to_psi(pa: RealSequence)</code>      | <code>NumpyArray</code> |
| <code>pa_to_psi(pa: SupportsDivide[R])</code> | <code>R</code>          |

Pa 换算为 psi。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>pa</code> | <code>float \| RealSequence \| SupportsDivide[R]</code> | <code>—</code> | Pa 数值。 |

**返回**

| 类型                                  | 说明                     |
| ------------------------------------- | ------------------------ |
| <code>float \| NumpyArray \| R</code> | 以 lb/in² 计的压力数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:842`

<a id="pressure-atm_to_pa"></a>

#### `atm_to_pa`

**重载**

| 调用形式                                         | 返回类型                |
| ------------------------------------------------ | ----------------------- |
| <code>atm_to_pa(atm: float)</code>               | <code>float</code>      |
| <code>atm_to_pa(atm: RealSequence)</code>        | <code>NumpyArray</code> |
| <code>atm_to_pa(atm: SupportsMultiply[R])</code> | <code>R</code>          |

标准大气压换算为 Pa。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>atm</code> | <code>float \| RealSequence \| SupportsMultiply[R]</code> | <code>—</code> | 以标准大气压计的数值。 |

**返回**

| 类型                                  | 说明      |
| ------------------------------------- | --------- |
| <code>float \| NumpyArray \| R</code> | Pa 数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:868`

<a id="pressure-pa_to_atm"></a>

#### `pa_to_atm`

**重载**

| 调用形式                                      | 返回类型                |
| --------------------------------------------- | ----------------------- |
| <code>pa_to_atm(pa: float)</code>             | <code>float</code>      |
| <code>pa_to_atm(pa: RealSequence)</code>      | <code>NumpyArray</code> |
| <code>pa_to_atm(pa: SupportsDivide[R])</code> | <code>R</code>          |

Pa 换算为标准大气压。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>pa</code> | <code>float \| RealSequence \| SupportsDivide[R]</code> | <code>—</code> | Pa 数值。 |

**返回**

| 类型                                  | 说明                   |
| ------------------------------------- | ---------------------- |
| <code>float \| NumpyArray \| R</code> | 以标准大气压计的数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:894`

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:685`

<a id="temperature"></a>

### `Temperature`

```python
class Temperature
```

温度单位换算，以开尔文为 SI 基准。

<a id="temperature-celsius_to_kelvin"></a>

#### `celsius_to_kelvin`

**重载**

| 调用形式                                          | 返回类型                |
| ------------------------------------------------- | ----------------------- |
| <code>celsius_to_kelvin(c: float)</code>          | <code>float</code>      |
| <code>celsius_to_kelvin(c: RealSequence)</code>   | <code>NumpyArray</code> |
| <code>celsius_to_kelvin(c: SupportsAdd[R])</code> | <code>R</code>          |

摄氏度换算为开尔文。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>c</code> | <code>float \| RealSequence \| SupportsAdd[R]</code> | <code>—</code> | 摄氏度数值。 |

**返回**

| 类型                                  | 说明         |
| ------------------------------------- | ------------ |
| <code>float \| NumpyArray \| R</code> | 开尔文数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:924`

<a id="temperature-kelvin_to_celsius"></a>

#### `kelvin_to_celsius`

**重载**

| 调用形式 | 返回类型 |
| --- | --- |
| <code>kelvin_to_celsius(k: float)</code> | <code>float</code> |
| <code>kelvin_to_celsius(k: RealSequence)</code> | <code>NumpyArray</code> |
| <code>kelvin_to_celsius(k: SupportsSubtract[R])</code> | <code>R</code> |

开尔文换算为摄氏度。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>k</code> | <code>float \| RealSequence \| SupportsSubtract[R]</code> | <code>—</code> | 开尔文数值。 |

**返回**

| 类型                                  | 说明         |
| ------------------------------------- | ------------ |
| <code>float \| NumpyArray \| R</code> | 摄氏度数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:950`

<a id="temperature-fahrenheit_to_kelvin"></a>

#### `fahrenheit_to_kelvin`

**重载**

| 调用形式 | 返回类型 |
| --- | --- |
| <code>fahrenheit_to_kelvin(f: float)</code> | <code>float</code> |
| <code>fahrenheit_to_kelvin(f: RealSequence)</code> | <code>NumpyArray</code> |
| <code>fahrenheit_to_kelvin(f: SupportsSubtract[SupportsMultiply[SupportsAdd[R]]])</code> | <code>R</code> |

华氏度换算为开尔文。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>f</code> | <code>float \| RealSequence \| SupportsSubtract[SupportsMultiply[SupportsAdd[R]]]</code> | <code>—</code> | 华氏度数值。 |

**返回**

| 类型                                  | 说明         |
| ------------------------------------- | ------------ |
| <code>float \| NumpyArray \| R</code> | 开尔文数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:978`

<a id="temperature-kelvin_to_fahrenheit"></a>

#### `kelvin_to_fahrenheit`

**重载**

| 调用形式 | 返回类型 |
| --- | --- |
| <code>kelvin_to_fahrenheit(k: float)</code> | <code>float</code> |
| <code>kelvin_to_fahrenheit(k: RealSequence)</code> | <code>NumpyArray</code> |
| <code>kelvin_to_fahrenheit(k: SupportsSubtract[SupportsMultiply[SupportsAdd[R]]])</code> | <code>R</code> |

开尔文换算为华氏度。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>k</code> | <code>float \| RealSequence \| SupportsSubtract[SupportsMultiply[SupportsAdd[R]]]</code> | <code>—</code> | 开尔文数值。 |

**返回**

| 类型                                  | 说明         |
| ------------------------------------- | ------------ |
| <code>float \| NumpyArray \| R</code> | 华氏度数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:1009`

<a id="temperature-rankine_to_kelvin"></a>

#### `rankine_to_kelvin`

**重载**

| 调用形式 | 返回类型 |
| --- | --- |
| <code>rankine_to_kelvin(r: float)</code> | <code>float</code> |
| <code>rankine_to_kelvin(r: RealSequence)</code> | <code>NumpyArray</code> |
| <code>rankine_to_kelvin(r: SupportsMultiply[R])</code> | <code>R</code> |

兰氏度换算为开尔文。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>r</code> | <code>float \| RealSequence \| SupportsMultiply[R]</code> | <code>—</code> | 兰氏度数值。 |

**返回**

| 类型                                  | 说明         |
| ------------------------------------- | ------------ |
| <code>float \| NumpyArray \| R</code> | 开尔文数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:1038`

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:909`

<a id="angle"></a>

### `Angle`

```python
class Angle
```

角度单位换算。

> [!NOTE]
>
> 本类支持标量、Sequence、原生数组与 Signal；Block 内也可使用 `fr.math.radians` 与 `fr.math.degrees` 构造角度换算表达式。

<a id="angle-deg_to_rad"></a>

#### `DEG_TO_RAD`

```python
DEG_TO_RAD: float = pi / 180.0
```

度到弧度的换算因子，即 π/180。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:1061`

<a id="angle-rad_to_deg"></a>

#### `RAD_TO_DEG`

```python
RAD_TO_DEG: float = 180.0 / pi
```

弧度到度的换算因子，即 180/π。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:1063`

<a id="angle-deg_to_rad"></a>

#### `deg_to_rad`

**重载**

| 调用形式                                          | 返回类型                |
| ------------------------------------------------- | ----------------------- |
| <code>deg_to_rad(deg: float)</code>               | <code>float</code>      |
| <code>deg_to_rad(deg: RealSequence)</code>        | <code>NumpyArray</code> |
| <code>deg_to_rad(deg: SupportsMultiply[R])</code> | <code>R</code>          |

度换算为弧度。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>deg</code> | <code>float \| RealSequence \| SupportsMultiply[R]</code> | <code>—</code> | 度数值。 |

**返回**

| 类型                                  | 说明       |
| ------------------------------------- | ---------- |
| <code>float \| NumpyArray \| R</code> | 弧度数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:1078`

<a id="angle-rad_to_deg"></a>

#### `rad_to_deg`

**重载**

| 调用形式                                          | 返回类型                |
| ------------------------------------------------- | ----------------------- |
| <code>rad_to_deg(rad: float)</code>               | <code>float</code>      |
| <code>rad_to_deg(rad: RealSequence)</code>        | <code>NumpyArray</code> |
| <code>rad_to_deg(rad: SupportsMultiply[R])</code> | <code>R</code>          |

弧度换算为度。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>rad</code> | <code>float \| RealSequence \| SupportsMultiply[R]</code> | <code>—</code> | 弧度数值。 |

**返回**

| 类型                                  | 说明     |
| ------------------------------------- | -------- |
| <code>float \| NumpyArray \| R</code> | 度数值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:1104`

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/units.py:1053`
