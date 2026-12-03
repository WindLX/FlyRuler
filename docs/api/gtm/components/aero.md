# fr_gtm.components.aero

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

GTM 大气、空速与气动载荷 Block。

## 公开成员

| 名称                                      | 类型 | 定义位置 |
| ----------------------------------------- | ---- | -------- |
| [`AeroConfig`](#aeroconfig)               | 类   | 本页     |
| [`AeroResult`](#aeroresult)               | 类   | 本页     |
| [`AerodynamicLoads`](#aerodynamicloads)   | 类   | 本页     |
| [`aerodynamic_loads`](#aerodynamic_loads) | 函数 | 本页     |
| [`Aero`](#aero)                           | 函数 | 本页     |

## 定义

<a id="aeroconfig"></a>

### `AeroConfig`

```python
class AeroConfig(BaseModel)
```

GTM 气动表、构型与载荷几何的单一配置。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>tables</code> | <code>AeroTableResources</code> | 校验过的气动资源，不参与配置序列化。 |
| <code>data_path</code> | <code>str \| None</code> | 气动资源文件路径；由 load 解析。 |
| <code>mode</code> | <code>Mode</code> | 襟翼与起落架气动构型。 |
| <code>interpolation_method</code> | <code>Literal['linear', 'cubic']</code> | 表内插值，默认 linear，可选 cubic。 |
| <code>extrapolation_method</code> | <code>Literal['polynomial', 'linear']</code> | cubic 表外延拓，默认 polynomial，可选 linear。 |
| <code>S</code> | <code>float</code> | 参考机翼面积，单位 m²。 |
| <code>b</code> | <code>float</code> | 翼展，单位 m，同时用于动导归一化和力矩换算。 |
| <code>Cbar</code> | <code>float</code> | 平均气动弦长，单位 m，同时用于动导归一化和力矩换算。 |
| <code>cg_pos</code> | <code>tuple[float, float, float]</code> | 重心位置，单位 m，机体三元素。 |
| <code>ref_cg</code> | <code>tuple[float, float, float]</code> | 气动参考点位置，单位 m，机体三元素。 |
| <code>control_arm_ratios</code> | <code>tuple[float, float, float, float]</code> | 四个升降舵分段的无量纲展向力臂 y/b，从左外侧到右外侧。 |

<a id="aeroconfig-model_config"></a>

#### `model_config`

```python
model_config = ConfigDict(arbitrary_types_allowed=True, extra='forbid')
```

允许 NumPy 资源，并拒绝已移除的嵌套配置字段。

实现位置：`models/fr_gtm/src/fr_gtm/components/aero.py:53`

<a id="aeroconfig-tables"></a>

#### `tables`

```python
tables: AeroTableResources
```

实现位置：`models/fr_gtm/src/fr_gtm/components/aero.py:56`

<a id="aeroconfig-data_path"></a>

#### `data_path`

```python
data_path: str | None = None
```

实现位置：`models/fr_gtm/src/fr_gtm/components/aero.py:57`

<a id="aeroconfig-mode"></a>

#### `mode`

```python
mode: Mode = Mode.NORMAL
```

实现位置：`models/fr_gtm/src/fr_gtm/components/aero.py:58`

<a id="aeroconfig-interpolation_method"></a>

#### `interpolation_method`

```python
interpolation_method: Literal['linear', 'cubic'] = 'linear'
```

实现位置：`models/fr_gtm/src/fr_gtm/components/aero.py:59`

<a id="aeroconfig-extrapolation_method"></a>

#### `extrapolation_method`

```python
extrapolation_method: Literal['polynomial', 'linear'] = 'polynomial'
```

实现位置：`models/fr_gtm/src/fr_gtm/components/aero.py:60`

<a id="aeroconfig-s"></a>

#### `S`

```python
S: float
```

实现位置：`models/fr_gtm/src/fr_gtm/components/aero.py:61`

<a id="aeroconfig-b"></a>

#### `b`

```python
b: float
```

实现位置：`models/fr_gtm/src/fr_gtm/components/aero.py:62`

<a id="aeroconfig-cbar"></a>

#### `Cbar`

```python
Cbar: float
```

实现位置：`models/fr_gtm/src/fr_gtm/components/aero.py:63`

<a id="aeroconfig-cg_pos"></a>

#### `cg_pos`

```python
cg_pos: tuple[float, float, float]
```

实现位置：`models/fr_gtm/src/fr_gtm/components/aero.py:64`

<a id="aeroconfig-ref_cg"></a>

#### `ref_cg`

```python
ref_cg: tuple[float, float, float]
```

实现位置：`models/fr_gtm/src/fr_gtm/components/aero.py:65`

<a id="aeroconfig-control_arm_ratios"></a>

#### `control_arm_ratios`

```python
control_arm_ratios: tuple[float, float, float, float] = (-0.07, -0.03, 0.03, 0.07)
```

实现位置：`models/fr_gtm/src/fr_gtm/components/aero.py:66`

<a id="aeroconfig-load"></a>

#### `load`

```python
def load(*, S: float, b: float, Cbar: float, cg_pos: tuple[float, float, float], ref_cg: tuple[float, float, float], mode: Mode | str = Mode.NORMAL, data_path: str | Path | None = None) -> AeroConfig
```

加载气动表并接收外部显式提供的几何，不依赖整机或飞机配置。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>S</code> | <code>float</code> | <code>—</code> | 参考机翼面积，单位 m²。 |
| <code>b</code> | <code>float</code> | <code>—</code> | 翼展，单位 m。 |
| <code>Cbar</code> | <code>float</code> | <code>—</code> | 平均气动弦长，单位 m。 |
| <code>cg_pos</code> | <code>tuple[float, float, float]</code> | <code>—</code> | 重心位置，单位 m，三个机体系分量。 |
| <code>ref_cg</code> | <code>tuple[float, float, float]</code> | <code>—</code> | 气动参考点位置，单位 m，三个机体系分量。 |
| <code>mode</code> | <code>Mode \| str</code> | <code>Mode.NORMAL</code> | 襟翼与起落架气动构型。 |
| <code>data_path</code> | <code>str \| Path \| None</code> | <code>None</code> | NPZ 文件或其所在目录；省略时使用包内资源。 |

**返回**

| 类型                    | 说明                       |
| ----------------------- | -------------------------- |
| <code>AeroConfig</code> | 表格与几何一致的气动配置。 |

实现位置：`models/fr_gtm/src/fr_gtm/components/aero.py:68`

实现位置：`models/fr_gtm/src/fr_gtm/components/aero.py:36`

<a id="aeroresult"></a>

### `AeroResult`

```python
class AeroResult(NamedTuple)
```

气动系数与 FRD 载荷结果。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>coefficients</code> | <code>Signal</code> | 六元气动系数，顺序为 <code>[CX, CY, CZ, Cl, Cm, Cn]</code>。 |
| <code>force</code> | <code>Signal</code> | 机体系气动力，单位 N。 |
| <code>moment</code> | <code>Signal</code> | 机体系气动力矩，单位 N·m。 |
| <code>reynolds</code> | <code>Signal</code> | 雷诺数，无量纲。 |

<a id="aeroresult-coefficients"></a>

#### `coefficients`

```python
coefficients: Signal
```

实现位置：`models/fr_gtm/src/fr_gtm/components/aero.py:127`

<a id="aeroresult-force"></a>

#### `force`

```python
force: Signal
```

实现位置：`models/fr_gtm/src/fr_gtm/components/aero.py:128`

<a id="aeroresult-moment"></a>

#### `moment`

```python
moment: Signal
```

实现位置：`models/fr_gtm/src/fr_gtm/components/aero.py:129`

<a id="aeroresult-reynolds"></a>

#### `reynolds`

```python
reynolds: Signal
```

实现位置：`models/fr_gtm/src/fr_gtm/components/aero.py:130`

实现位置：`models/fr_gtm/src/fr_gtm/components/aero.py:117`

<a id="aerodynamicloads"></a>

### `AerodynamicLoads`

```python
class AerodynamicLoads(Protocol)
```

构建期载荷回调；输入形状、单位和参考点与 aerodynamic_loads 相同。

**运算符**

| 运算符          | 方法                                  | 说明 |
| --------------- | ------------------------------------- | ---- |
| <code>()</code> | <code>&#95;&#95;call&#95;&#95;</code> | —    |

实现位置：`models/fr_gtm/src/fr_gtm/components/aero.py:571`

<a id="aerodynamic_loads"></a>

### `aerodynamic_loads`

```python
def aerodynamic_loads(cfg: AeroConfig, *, altitude: Signal, mach: Signal, qbar: Signal, alpha: Signal, beta: Signal, tas: Signal, pqr: Signal, surfaces: Signal, c_static_unc: Signal, c_e_unc: Signal, c_a_unc: Signal, c_r_unc: Signal) -> AeroResult
```

把静态、操纵与动导系数合成为 FRD 载荷。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>AeroConfig</code> | <code>—</code> | 气动配置，提供表格、构型、参考面积/长度与力矩参考点。 |
| <code>altitude</code> | <code>Signal</code> | <code>—</code> | 几何高度，单位 m。 |
| <code>mach</code> | <code>Signal</code> | <code>—</code> | 马赫数，无量纲。 |
| <code>qbar</code> | <code>Signal</code> | <code>—</code> | 动压，单位 Pa。 |
| <code>alpha</code> | <code>Signal</code> | <code>—</code> | 迎角，单位 deg。 |
| <code>beta</code> | <code>Signal</code> | <code>—</code> | 侧滑角，单位 deg。 |
| <code>tas</code> | <code>Signal</code> | <code>—</code> | 真空速，单位 m/s。 |
| <code>pqr</code> | <code>Signal</code> | <code>—</code> | 相对气流的机体系角速率，单位 rad/s。 |
| <code>surfaces</code> | <code>Signal</code> | <code>—</code> | 三个舵面位置 <code>[elevator, aileron, rudder]</code>，单位 deg； 油门不参与气动。 |
| <code>c_static_unc</code> | <code>Signal</code> | <code>—</code> | 六个静态系数的相对不确定性增量。 |
| <code>c_e_unc</code> | <code>Signal</code> | <code>—</code> | 三个升降舵系数的相对不确定性增量。 |
| <code>c_a_unc</code> | <code>Signal</code> | <code>—</code> | 六个副翼系数的相对不确定性增量。 |
| <code>c_r_unc</code> | <code>Signal</code> | <code>—</code> | 六个方向舵系数的相对不确定性增量。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>AeroResult</code> | 六元系数、机体系力（N）、机体系力矩（N·m）与雷诺数。 |

> [!NOTE]
>
> 力系数占前三个通道，力矩系数使用参考长度 `[b, Cbar, b]`；最后的 `arm x force` 把载荷从气动参考点平移到配置的重心。

实现位置：`models/fr_gtm/src/fr_gtm/components/aero.py:593`

<a id="aero"></a>

### `Aero`

```python
def Aero(cfg: AeroConfig, *, aero_loads: AerodynamicLoads = aerodynamic_loads) -> None
```

计算相对气流空速与 GTM 气动力/力矩。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>AeroConfig</code> | <code>—</code> | 气动表、构型、参考几何与力矩参考点配置。 |
| <code>aero_loads</code> | <code>AerodynamicLoads</code> | <code>aerodynamic_loads</code> | 使用 FlyRuler Signal 组图的气动载荷算法。 |

> [!NOTE]
>
> 高度使用正向上的 m；速度、角速率和风均在机体 FRD 中。气动查表坐标保留 deg，因此 alpha/beta 在本块边界处换算；动导分解前先扣除突风角速率。位置、姿态变换与 NED 航迹角由系统/刚体负责。

实现位置：`models/fr_gtm/src/fr_gtm/components/aero.py:659`
