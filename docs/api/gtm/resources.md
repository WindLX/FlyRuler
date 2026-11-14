# fr_gtm.resources

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

冻结 GTM 气动表的有类型读取与校验。

## 公开成员

| 名称                                                  | 类型 | 定义位置 |
| ----------------------------------------------------- | ---- | -------- |
| [`AeroTableResources`](#aerotableresources)           | 类   | 本页     |
| [`BasicAirframeTables`](#basicairframetables)         | 类   | 本页     |
| [`ControlSurfaceTables`](#controlsurfacetables)       | 类   | 本页     |
| [`DynamicDerivativeTables`](#dynamicderivativetables) | 类   | 本页     |
| [`ReynoldsTables`](#reynoldstables)                   | 类   | 本页     |
| [`load_aero_tables`](#load_aero_tables)               | 函数 | 本页     |

## 定义

<a id="aerotableresources"></a>

### `AeroTableResources`

```python
class AeroTableResources(reynolds: ReynoldsTables, basic_airframe: BasicAirframeTables, control_surfaces: ControlSurfaceTables, dynamic_derivatives: DynamicDerivativeTables)
```

模型私有冻结气动资源。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>reynolds</code> | <code>ReynoldsTables</code> | 高度/马赫数到雷诺数的二维表。 |
| <code>basic_airframe</code> | <code>BasicAirframeTables</code> | 基线机体 C2/C4 系数及各自坐标轴。 |
| <code>control_surfaces</code> | <code>ControlSurfaceTables</code> | 三类舵面增量系数及各自坐标轴。 |
| <code>dynamic_derivatives</code> | <code>DynamicDerivativeTables</code> | 角速率导数系数及各自坐标轴。 |

<a id="aerotableresources-reynolds"></a>

#### `reynolds`

```python
reynolds: ReynoldsTables
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:131`

<a id="aerotableresources-basic_airframe"></a>

#### `basic_airframe`

```python
basic_airframe: BasicAirframeTables
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:132`

<a id="aerotableresources-control_surfaces"></a>

#### `control_surfaces`

```python
control_surfaces: ControlSurfaceTables
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:133`

<a id="aerotableresources-dynamic_derivatives"></a>

#### `dynamic_derivatives`

```python
dynamic_derivatives: DynamicDerivativeTables
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:134`

<a id="aerotableresources-__init__"></a>

#### `__init__`

```python
def __init__(reynolds: ReynoldsTables, basic_airframe: BasicAirframeTables, control_surfaces: ControlSurfaceTables, dynamic_derivatives: DynamicDerivativeTables) -> None
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py`

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:120`

<a id="basicairframetables"></a>

### `BasicAirframeTables`

```python
class BasicAirframeTables(alpha_c2: NDArray[np.float64], beta_c2: NDArray[np.float64], reynolds_c2: NDArray[np.float64], cx_cz: NDArray[np.float64], alpha_c4: NDArray[np.float64], beta_c4: NDArray[np.float64], cy_cl_cm_cn: NDArray[np.float64])
```

基线机体 C2/C4 系数表及其插值轴。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>alpha_c2</code> | <code>NDArray[np.float64]</code> | C2 迎角坐标，单位 deg。 |
| <code>beta_c2</code> | <code>NDArray[np.float64]</code> | C2 侧滑角坐标，单位 deg。 |
| <code>reynolds_c2</code> | <code>NDArray[np.float64]</code> | C2 雷诺数坐标。 |
| <code>cx_cz</code> | <code>NDArray[np.float64]</code> | <code>[CX, CZ]</code> 系数表，轴顺序为迎角、侧滑角、雷诺数、系数。 |
| <code>alpha_c4</code> | <code>NDArray[np.float64]</code> | C4 迎角坐标，单位 deg。 |
| <code>beta_c4</code> | <code>NDArray[np.float64]</code> | C4 侧滑角坐标，单位 deg。 |
| <code>cy_cl_cm_cn</code> | <code>NDArray[np.float64]</code> | <code>[CY, Cl, Cm, Cn]</code> 系数表，轴顺序为迎角、侧滑角、系数。 |

<a id="basicairframetables-alpha_c2"></a>

#### `alpha_c2`

```python
alpha_c2: NDArray[np.float64]
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:41`

<a id="basicairframetables-beta_c2"></a>

#### `beta_c2`

```python
beta_c2: NDArray[np.float64]
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:42`

<a id="basicairframetables-reynolds_c2"></a>

#### `reynolds_c2`

```python
reynolds_c2: NDArray[np.float64]
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:43`

<a id="basicairframetables-cx_cz"></a>

#### `cx_cz`

```python
cx_cz: NDArray[np.float64]
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:44`

<a id="basicairframetables-alpha_c4"></a>

#### `alpha_c4`

```python
alpha_c4: NDArray[np.float64]
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:45`

<a id="basicairframetables-beta_c4"></a>

#### `beta_c4`

```python
beta_c4: NDArray[np.float64]
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:46`

<a id="basicairframetables-cy_cl_cm_cn"></a>

#### `cy_cl_cm_cn`

```python
cy_cl_cm_cn: NDArray[np.float64]
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:47`

<a id="basicairframetables-__init__"></a>

#### `__init__`

```python
def __init__(alpha_c2: NDArray[np.float64], beta_c2: NDArray[np.float64], reynolds_c2: NDArray[np.float64], cx_cz: NDArray[np.float64], alpha_c4: NDArray[np.float64], beta_c4: NDArray[np.float64], cy_cl_cm_cn: NDArray[np.float64]) -> None
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py`

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:27`

<a id="controlsurfacetables"></a>

### `ControlSurfaceTables`

```python
class ControlSurfaceTables(alpha_elevator: NDArray[np.float64], beta_elevator: NDArray[np.float64], stabilizer: NDArray[np.float64], elevator: NDArray[np.float64], elevator_data: NDArray[np.float64], alpha_aileron: NDArray[np.float64], beta_aileron: NDArray[np.float64], aileron: NDArray[np.float64], aileron_data: NDArray[np.float64], alpha_rudder: NDArray[np.float64], beta_rudder: NDArray[np.float64], rudder: NDArray[np.float64], rudder_data: NDArray[np.float64])
```

升降舵、副翼和方向舵增量表及其插值轴。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>alpha_elevator</code> | <code>NDArray[np.float64]</code> | 升降舵迎角坐标，单位 deg。 |
| <code>beta_elevator</code> | <code>NDArray[np.float64]</code> | 升降舵侧滑角坐标，单位 deg。 |
| <code>stabilizer</code> | <code>NDArray[np.float64]</code> | 平尾偏角坐标，单位 deg。 |
| <code>elevator</code> | <code>NDArray[np.float64]</code> | 升降舵偏角坐标，单位 deg。 |
| <code>elevator_data</code> | <code>NDArray[np.float64]</code> | 升降舵三系数增量表。 |
| <code>alpha_aileron</code> | <code>NDArray[np.float64]</code> | 副翼迎角坐标，单位 deg。 |
| <code>beta_aileron</code> | <code>NDArray[np.float64]</code> | 副翼侧滑角坐标，单位 deg。 |
| <code>aileron</code> | <code>NDArray[np.float64]</code> | 副翼偏角坐标，单位 deg。 |
| <code>aileron_data</code> | <code>NDArray[np.float64]</code> | 副翼六系数增量表。 |
| <code>alpha_rudder</code> | <code>NDArray[np.float64]</code> | 方向舵迎角坐标，单位 deg。 |
| <code>beta_rudder</code> | <code>NDArray[np.float64]</code> | 方向舵侧滑角坐标，单位 deg。 |
| <code>rudder</code> | <code>NDArray[np.float64]</code> | 方向舵偏角坐标，单位 deg。 |
| <code>rudder_data</code> | <code>NDArray[np.float64]</code> | 方向舵六系数增量表。 |

<a id="controlsurfacetables-alpha_elevator"></a>

#### `alpha_elevator`

```python
alpha_elevator: NDArray[np.float64]
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:70`

<a id="controlsurfacetables-beta_elevator"></a>

#### `beta_elevator`

```python
beta_elevator: NDArray[np.float64]
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:71`

<a id="controlsurfacetables-stabilizer"></a>

#### `stabilizer`

```python
stabilizer: NDArray[np.float64]
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:72`

<a id="controlsurfacetables-elevator"></a>

#### `elevator`

```python
elevator: NDArray[np.float64]
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:73`

<a id="controlsurfacetables-elevator_data"></a>

#### `elevator_data`

```python
elevator_data: NDArray[np.float64]
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:74`

<a id="controlsurfacetables-alpha_aileron"></a>

#### `alpha_aileron`

```python
alpha_aileron: NDArray[np.float64]
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:75`

<a id="controlsurfacetables-beta_aileron"></a>

#### `beta_aileron`

```python
beta_aileron: NDArray[np.float64]
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:76`

<a id="controlsurfacetables-aileron"></a>

#### `aileron`

```python
aileron: NDArray[np.float64]
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:77`

<a id="controlsurfacetables-aileron_data"></a>

#### `aileron_data`

```python
aileron_data: NDArray[np.float64]
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:78`

<a id="controlsurfacetables-alpha_rudder"></a>

#### `alpha_rudder`

```python
alpha_rudder: NDArray[np.float64]
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:79`

<a id="controlsurfacetables-beta_rudder"></a>

#### `beta_rudder`

```python
beta_rudder: NDArray[np.float64]
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:80`

<a id="controlsurfacetables-rudder"></a>

#### `rudder`

```python
rudder: NDArray[np.float64]
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:81`

<a id="controlsurfacetables-rudder_data"></a>

#### `rudder_data`

```python
rudder_data: NDArray[np.float64]
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:82`

<a id="controlsurfacetables-__init__"></a>

#### `__init__`

```python
def __init__(alpha_elevator: NDArray[np.float64], beta_elevator: NDArray[np.float64], stabilizer: NDArray[np.float64], elevator: NDArray[np.float64], elevator_data: NDArray[np.float64], alpha_aileron: NDArray[np.float64], beta_aileron: NDArray[np.float64], aileron: NDArray[np.float64], aileron_data: NDArray[np.float64], alpha_rudder: NDArray[np.float64], beta_rudder: NDArray[np.float64], rudder: NDArray[np.float64], rudder_data: NDArray[np.float64]) -> None
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py`

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:50`

<a id="dynamicderivativetables"></a>

### `DynamicDerivativeTables`

```python
class DynamicDerivativeTables(alpha_p: NDArray[np.float64], phat: NDArray[np.float64], p: NDArray[np.float64], alpha_q: NDArray[np.float64], qhat: NDArray[np.float64], q: NDArray[np.float64], alpha_r: NDArray[np.float64], rhat: NDArray[np.float64], r: NDArray[np.float64], alpha_w: NDArray[np.float64], what: NDArray[np.float64], beta_w: NDArray[np.float64], w: NDArray[np.float64])
```

Kalviste p/q/r 和 w 轴动态导数表及其插值轴。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>alpha_p</code> | <code>NDArray[np.float64]</code> | p 表迎角坐标，单位 deg。 |
| <code>phat</code> | <code>NDArray[np.float64]</code> | 归一化滚转角速率坐标。 |
| <code>p</code> | <code>NDArray[np.float64]</code> | p 轴三系数导数表。 |
| <code>alpha_q</code> | <code>NDArray[np.float64]</code> | q 表迎角坐标，单位 deg。 |
| <code>qhat</code> | <code>NDArray[np.float64]</code> | 归一化俯仰角速率坐标。 |
| <code>q</code> | <code>NDArray[np.float64]</code> | q 轴三系数导数表。 |
| <code>alpha_r</code> | <code>NDArray[np.float64]</code> | r 表迎角坐标，单位 deg。 |
| <code>rhat</code> | <code>NDArray[np.float64]</code> | 归一化偏航角速率坐标。 |
| <code>r</code> | <code>NDArray[np.float64]</code> | r 轴三系数导数表。 |
| <code>alpha_w</code> | <code>NDArray[np.float64]</code> | w 表迎角坐标，单位 deg。 |
| <code>what</code> | <code>NDArray[np.float64]</code> | 归一化 w 坐标。 |
| <code>beta_w</code> | <code>NDArray[np.float64]</code> | w 表侧滑角坐标，单位 deg。 |
| <code>w</code> | <code>NDArray[np.float64]</code> | 六系数耦合导数表。 |

<a id="dynamicderivativetables-alpha_p"></a>

#### `alpha_p`

```python
alpha_p: NDArray[np.float64]
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:105`

<a id="dynamicderivativetables-phat"></a>

#### `phat`

```python
phat: NDArray[np.float64]
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:106`

<a id="dynamicderivativetables-p"></a>

#### `p`

```python
p: NDArray[np.float64]
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:107`

<a id="dynamicderivativetables-alpha_q"></a>

#### `alpha_q`

```python
alpha_q: NDArray[np.float64]
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:108`

<a id="dynamicderivativetables-qhat"></a>

#### `qhat`

```python
qhat: NDArray[np.float64]
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:109`

<a id="dynamicderivativetables-q"></a>

#### `q`

```python
q: NDArray[np.float64]
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:110`

<a id="dynamicderivativetables-alpha_r"></a>

#### `alpha_r`

```python
alpha_r: NDArray[np.float64]
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:111`

<a id="dynamicderivativetables-rhat"></a>

#### `rhat`

```python
rhat: NDArray[np.float64]
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:112`

<a id="dynamicderivativetables-r"></a>

#### `r`

```python
r: NDArray[np.float64]
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:113`

<a id="dynamicderivativetables-alpha_w"></a>

#### `alpha_w`

```python
alpha_w: NDArray[np.float64]
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:114`

<a id="dynamicderivativetables-what"></a>

#### `what`

```python
what: NDArray[np.float64]
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:115`

<a id="dynamicderivativetables-beta_w"></a>

#### `beta_w`

```python
beta_w: NDArray[np.float64]
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:116`

<a id="dynamicderivativetables-w"></a>

#### `w`

```python
w: NDArray[np.float64]
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:117`

<a id="dynamicderivativetables-__init__"></a>

#### `__init__`

```python
def __init__(alpha_p: NDArray[np.float64], phat: NDArray[np.float64], p: NDArray[np.float64], alpha_q: NDArray[np.float64], qhat: NDArray[np.float64], q: NDArray[np.float64], alpha_r: NDArray[np.float64], rhat: NDArray[np.float64], r: NDArray[np.float64], alpha_w: NDArray[np.float64], what: NDArray[np.float64], beta_w: NDArray[np.float64], w: NDArray[np.float64]) -> None
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py`

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:85`

<a id="reynoldstables"></a>

### `ReynoldsTables`

```python
class ReynoldsTables(altitude_ft: NDArray[np.float64], mach: NDArray[np.float64], values: NDArray[np.float64])
```

雷诺数换算网格和结果表。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>altitude_ft</code> | <code>NDArray[np.float64]</code> | 英尺高度坐标轴。 |
| <code>mach</code> | <code>NDArray[np.float64]</code> | 马赫数坐标轴。 |
| <code>values</code> | <code>NDArray[np.float64]</code> | 高度/马赫数网格上的雷诺数，轴顺序为高度、马赫数。 |

<a id="reynoldstables-altitude_ft"></a>

#### `altitude_ft`

```python
altitude_ft: NDArray[np.float64]
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:22`

<a id="reynoldstables-mach"></a>

#### `mach`

```python
mach: NDArray[np.float64]
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:23`

<a id="reynoldstables-values"></a>

#### `values`

```python
values: NDArray[np.float64]
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:24`

<a id="reynoldstables-__init__"></a>

#### `__init__`

```python
def __init__(altitude_ft: NDArray[np.float64], mach: NDArray[np.float64], values: NDArray[np.float64]) -> None
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py`

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:12`

<a id="load_aero_tables"></a>

### `load_aero_tables`

```python
def load_aero_tables(path: str | Path) -> AeroTableResources
```

加载 GTM NPZ 气动资源并校验坐标轴、表形状和有限值。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>path</code> | <code>str \| Path</code> | <code>—</code> | <code>aero_tables.npz</code> 文件路径。 |

**返回**

| 类型                            | 说明                                 |
| ------------------------------- | ------------------------------------ |
| <code>AeroTableResources</code> | 校验过且按物理分组组织的气动表资源。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>FileNotFoundError</code> | 文件不存在时由 NumPy 抛出。 |
| <code>ValueError</code> | 坐标轴非法、表格形状不符或数据包含非有限值时抛出。 |
| <code>KeyError</code> | NPZ 缺少必需数组时抛出。 |

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:137`
