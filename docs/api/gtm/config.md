# fr_gtm.config

> 本页由 `fr-docs gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

FlyRuler GTM 模型的配置对象。

源 `gtm_ad` 包构建一个大型运行时配置对象；本模块保留相同的默认参数推导，但把数据暴露为 FlyRuler `BaseModel`，使每个子系统只接收自己拥有的配置。

## 公开成员

| 名称                                                      | 类型 | 定义位置 |
| --------------------------------------------------------- | ---- | -------- |
| [`ActuatorConfig`](#actuatorconfig)                       | 类   | 本页     |
| [`AeroConfig`](#aeroconfig)                               | 类   | 本页     |
| [`AeroForceMomentConfig`](#aeroforcemomentconfig)         | 类   | 本页     |
| [`AircraftConfig`](#aircraftconfig)                       | 类   | 本页     |
| [`ControlSurfacesConfig`](#controlsurfacesconfig)         | 类   | 本页     |
| [`DynamicDerivativesConfig`](#dynamicderivativesconfig)   | 类   | 本页     |
| [`EngineConfig`](#engineconfig)                           | 类   | 本页     |
| [`EngineLagConfig`](#enginelagconfig)                     | 类   | 本页     |
| [`FirstOrderEngineLagConfig`](#firstorderenginelagconfig) | 类   | 本页     |
| [`GTMConfig`](#gtmconfig)                                 | 类   | 本页     |
| [`Mode`](#mode)                                           | 类   | 本页     |
| [`SensorConfig`](#sensorconfig)                           | 类   | 本页     |
| [`SensorSingleConfig`](#sensorsingleconfig)               | 类   | 本页     |
| [`UncertaintyConfig`](#uncertaintyconfig)                 | 类   | 本页     |
| [`WindConfig`](#windconfig)                               | 类   | 本页     |

## 定义

<a id="actuatorconfig"></a>

### `ActuatorConfig`

```python
class ActuatorConfig(BaseModel)
```

`[升降舵, 副翼左右, 方向舵]` 的作动器动力学限幅。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>gain</code> | <code>list[float]</code> | 一阶作动器增益，三元素。 |
| <code>rate_limit</code> | <code>list[float]</code> | 速率上限，单位 deg/s，三元素且必须为正。 |
| <code>position_lower</code> | <code>list[float]</code> | 位置下限，单位 deg，三元素。 |
| <code>position_upper</code> | <code>list[float]</code> | 位置上限，单位 deg，三元素。 |

> [!NOTE]
>
> 三个向量的排列均为 `[elevator, aileron, rudder]`；位置下限必须严格小于上限。油门不是作动器通道，它的指令直接进入 `Engine` 的可配置滞后。

<a id="actuatorconfig-gain"></a>

#### `gain`

```python
gain: list[float] = []
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:610`

<a id="actuatorconfig-rate_limit"></a>

#### `rate_limit`

```python
rate_limit: list[float] = []
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:611`

<a id="actuatorconfig-position_lower"></a>

#### `position_lower`

```python
position_lower: list[float] = [-30.0, -20.0, -30.0]
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:612`

<a id="actuatorconfig-position_upper"></a>

#### `position_upper`

```python
position_upper: list[float] = [20.0, 20.0, 30.0]
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:615`

<a id="actuatorconfig-validate_channels"></a>

#### `validate_channels`

```python
def validate_channels() -> 'ActuatorConfig'
```

校验三个作动器通道向量同长、有限，且限幅关系自洽。

**返回**

| 类型                          | 说明                 |
| ----------------------------- | -------------------- |
| <code>'ActuatorConfig'</code> | 通过校验的自身实例。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>ValueError</code> | 非空向量长度不为 3 或含非有限值、位置下限不低于 上限，或速率上限非正。 |

实现位置：`models/fr_gtm/src/fr_gtm/config.py:619`

实现位置：`models/fr_gtm/src/fr_gtm/config.py:596`

<a id="aeroconfig"></a>

### `AeroConfig`

```python
class AeroConfig(BaseModel)
```

全部 GTM 气动表与力/力矩几何。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>data_path</code> | <code>str \| None</code> | 可选的 <code>aero_tables.npz</code> 路径或其所在目录；为 <code>None</code> 时 使用包内资源。 |
| <code>tables</code> | <code>AeroTableResources</code> | 经过校验的冻结气动表资源。 |
| <code>interpolation_method</code> | <code>Literal['linear', 'cubic']</code> | 编译期统一插值方法；默认 linear，cubic 显式启用。 |
| <code>extrapolation_method</code> | <code>Literal['polynomial', 'linear']</code> | cubic默认延续边缘多项式；linear选择跨边界C¹的切线延拓。 |
| <code>control_surfaces</code> | <code>ControlSurfacesConfig</code> | 舵面展向力臂。 |
| <code>dynamic_derivatives</code> | <code>DynamicDerivativesConfig</code> | Kalviste 动导参考长度。 |
| <code>force_moment</code> | <code>AeroForceMomentConfig</code> | 参考面积/长度与气动中心偏置。 |

> [!NOTE]
>
> `tables` 被排除在配置序列化之外，避免 JSON/TOML 配置复制大型数组。

<a id="aeroconfig-data_path"></a>

#### `data_path`

```python
data_path: str | None = None
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:666`

<a id="aeroconfig-tables"></a>

#### `tables`

```python
tables: AeroTableResources
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:667`

<a id="aeroconfig-interpolation_method"></a>

#### `interpolation_method`

```python
interpolation_method: Literal['linear', 'cubic'] = 'linear'
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:668`

<a id="aeroconfig-extrapolation_method"></a>

#### `extrapolation_method`

```python
extrapolation_method: Literal['polynomial', 'linear'] = 'polynomial'
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:669`

<a id="aeroconfig-control_surfaces"></a>

#### `control_surfaces`

```python
control_surfaces: ControlSurfacesConfig = ControlSurfacesConfig()
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:670`

<a id="aeroconfig-dynamic_derivatives"></a>

#### `dynamic_derivatives`

```python
dynamic_derivatives: DynamicDerivativesConfig = DynamicDerivativesConfig()
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:673`

<a id="aeroconfig-force_moment"></a>

#### `force_moment`

```python
force_moment: AeroForceMomentConfig = AeroForceMomentConfig()
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:676`

实现位置：`models/fr_gtm/src/fr_gtm/config.py:648`

<a id="aeroforcemomentconfig"></a>

### `AeroForceMomentConfig`

```python
class AeroForceMomentConfig(BaseModel)
```

国际单位制下的参考面积与长度及气动中心偏置。

**属性**

| 名称               | 类型               | 说明                           |
| ------------------ | ------------------ | ------------------------------ |
| <code>Sref</code>  | <code>float</code> | 参考机翼面积，单位 m²。        |
| <code>b</code>     | <code>float</code> | 翼展，单位 m。                 |
| <code>Cbar</code>  | <code>float</code> | 平均气动弦长，单位 m。         |
| <code>arm_x</code> | <code>float</code> | 压心相对重心的偏置 x，单位 m。 |
| <code>arm_y</code> | <code>float</code> | 压心相对重心的偏置 y，单位 m。 |
| <code>arm_z</code> | <code>float</code> | 压心相对重心的偏置 z，单位 m。 |

<a id="aeroforcemomentconfig-sref"></a>

#### `Sref`

```python
Sref: float = 1.0
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:468`

<a id="aeroforcemomentconfig-b"></a>

#### `b`

```python
b: float = 1.0
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:469`

<a id="aeroforcemomentconfig-cbar"></a>

#### `Cbar`

```python
Cbar: float = 1.0
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:470`

<a id="aeroforcemomentconfig-arm_x"></a>

#### `arm_x`

```python
arm_x: float = 0.0
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:471`

<a id="aeroforcemomentconfig-arm_y"></a>

#### `arm_y`

```python
arm_y: float = 0.0
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:472`

<a id="aeroforcemomentconfig-arm_z"></a>

#### `arm_z`

```python
arm_z: float = 0.0
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:473`

实现位置：`models/fr_gtm/src/fr_gtm/config.py:456`

<a id="aircraftconfig"></a>

### `AircraftConfig`

```python
class AircraftConfig(BaseModel)
```

标称飞机几何与质量特性。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>w0</code> | <code>float</code> | 标称飞机重量，单位 N。 |
| <code>inertia0</code> | <code>list[float]</code> | <code>[Ixx, Iyy, Izz, Ixz, Iyz, Ixy]</code>，单位 kg·m²。 |
| <code>S</code> | <code>float</code> | 参考机翼面积，单位 m²。 |
| <code>Cbar</code> | <code>float</code> | 平均气动弦长，单位 m。 |
| <code>b</code> | <code>float</code> | 翼展，单位 m。 |
| <code>le_mac</code> | <code>float</code> | 平均气动弦前缘到机头的距离，单位 m。 |
| <code>cg_pos0</code> | <code>list[float]</code> | 重心相对机头位置，单位 m，机体三元素。 |
| <code>ref_cg</code> | <code>list[float]</code> | 气动参考重心相对机头位置，单位 m，机体三元素。 |
| <code>engl_pos</code> | <code>list[float]</code> | 左发安装位置，单位 m，机体三元素。 |
| <code>engr_pos</code> | <code>list[float]</code> | 右发安装位置，单位 m，机体三元素。 |
| <code>engl_ang</code> | <code>list[float]</code> | 左发 <code>[roll, pitch, yaw]</code> 安装角，单位 deg。 |
| <code>engr_ang</code> | <code>list[float]</code> | 右发 <code>[roll, pitch, yaw]</code> 安装角，单位 deg。 |

> [!NOTE]
>
> 除字段名特别说明外均为 SI 单位。默认值由 `gtm_ad` 缩比模型数据与全尺寸缩放规则生成。重量与参考几何必须为正，`inertia0` 必须给出正定的惯量张量，各三元素向量必须是有限值。

<a id="aircraftconfig-w0"></a>

#### `w0`

```python
w0: float = Force.lbf_to_n(185000.0)
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:499`

<a id="aircraftconfig-inertia0"></a>

#### `inertia0`

```python
inertia0: list[float] = Inertia.slug_ft2_to_kg_m2(np.array([1770000.0, 5680000.0, 7270000.0, 160000.0, 0.0, 0.0])).tolist()
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:500`

<a id="aircraftconfig-s"></a>

#### `S`

```python
S: float = 5.9018 * (1.0 / 0.055) ** 2 * Length.ft_to_m(1.0) ** 2
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:516`

<a id="aircraftconfig-cbar"></a>

#### `Cbar`

```python
Cbar: float = Length.ft_to_m(0.9153 * (1.0 / 0.055))
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:517`

<a id="aircraftconfig-b"></a>

#### `b`

```python
b: float = Length.ft_to_m(6.8488 * (1.0 / 0.055))
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:518`

<a id="aircraftconfig-le_mac"></a>

#### `le_mac`

```python
le_mac: float = Length.ft_to_m(4.5462 * (1.0 / 0.055))
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:519`

<a id="aircraftconfig-cg_pos0"></a>

#### `cg_pos0`

```python
cg_pos0: list[float] = []
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:520`

<a id="aircraftconfig-ref_cg"></a>

#### `ref_cg`

```python
ref_cg: list[float] = []
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:521`

<a id="aircraftconfig-engl_pos"></a>

#### `engl_pos`

```python
engl_pos: list[float] = []
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:524`

<a id="aircraftconfig-engr_pos"></a>

#### `engr_pos`

```python
engr_pos: list[float] = []
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:525`

<a id="aircraftconfig-engl_ang"></a>

#### `engl_ang`

```python
engl_ang: list[float] = [0.0, 1.98, 2.22]
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:526`

<a id="aircraftconfig-engr_ang"></a>

#### `engr_ang`

```python
engr_ang: list[float] = [0.0, 1.95, -1.18]
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:529`

<a id="aircraftconfig-validate_geometry_and_inertia"></a>

#### `validate_geometry_and_inertia`

```python
def validate_geometry_and_inertia() -> 'AircraftConfig'
```

校验重量与参考几何为正、惯量张量正定。

`w0`、`S`、`Cbar`、`b` 必须为正；`inertia0` 必须是 6 个有限值且按源模型符号约定展开的惯量张量正定；`cg_pos0`、`ref_cg` 与四个发动机位置/安装角向量必须为空或 3 个有限值。

**返回**

| 类型                          | 说明                 |
| ----------------------------- | -------------------- |
| <code>'AircraftConfig'</code> | 通过校验的自身实例。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>ValueError</code> | 重量或参考几何非正、惯量向量非法或张量非正定， 或几何向量长度不是 3、含非有限值。 |

实现位置：`models/fr_gtm/src/fr_gtm/config.py:533`

实现位置：`models/fr_gtm/src/fr_gtm/config.py:476`

<a id="controlsurfacesconfig"></a>

### `ControlSurfacesConfig`

```python
class ControlSurfacesConfig(BaseModel)
```

舵面展向力臂。

**属性**

| 名称                       | 类型               | 说明                   |
| -------------------------- | ------------------ | ---------------------- |
| <code>arm_left_out</code>  | <code>float</code> | 左外副翼力臂，单位 m。 |
| <code>arm_left_in</code>   | <code>float</code> | 左内副翼力臂，单位 m。 |
| <code>arm_right_in</code>  | <code>float</code> | 右内副翼力臂，单位 m。 |
| <code>arm_right_out</code> | <code>float</code> | 右外副翼力臂，单位 m。 |

<a id="controlsurfacesconfig-arm_left_out"></a>

#### `arm_left_out`

```python
arm_left_out: float = -0.07
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:438`

<a id="controlsurfacesconfig-arm_left_in"></a>

#### `arm_left_in`

```python
arm_left_in: float = -0.03
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:439`

<a id="controlsurfacesconfig-arm_right_in"></a>

#### `arm_right_in`

```python
arm_right_in: float = 0.03
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:440`

<a id="controlsurfacesconfig-arm_right_out"></a>

#### `arm_right_out`

```python
arm_right_out: float = 0.07
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:441`

实现位置：`models/fr_gtm/src/fr_gtm/config.py:428`

<a id="dynamicderivativesconfig"></a>

### `DynamicDerivativesConfig`

```python
class DynamicDerivativesConfig(BaseModel)
```

Kalviste 角速率分解使用的参考长度。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>b</code> | <code>float</code> | 翼展，单位 m，用于归一化 p/r。 |
| <code>Cbar</code> | <code>float</code> | 平均气动弦长，单位 m，用于归一化 q。 |

<a id="dynamicderivativesconfig-b"></a>

#### `b`

```python
b: float = 6.0
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:452`

<a id="dynamicderivativesconfig-cbar"></a>

#### `Cbar`

```python
Cbar: float = 1.0
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:453`

实现位置：`models/fr_gtm/src/fr_gtm/config.py:444`

<a id="engineconfig"></a>

### `EngineConfig`

```python
class EngineConfig(BaseModel)
```

GTM 双发推力与陀螺力矩配置。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>T_gain</code> | <code>float</code> | 推力增益，把模型推力换算为 N。 |
| <code>h_gain</code> | <code>float</code> | 角动量增益，单位 (kg·m²)/(slug·ft²)。 |
| <code>RPMref_gain</code> | <code>float</code> | 参考 RPM 缩放增益。 |
| <code>ram_drag_coeff</code> | <code>float</code> | 冲压阻力系数。 |
| <code>S</code> | <code>float</code> | 冲压阻力使用的参考机翼面积，单位 m²。 |
| <code>shaft_diameter</code> | <code>float</code> | 转轴直径，单位 ft，沿用源模型。 |
| <code>shaft_length</code> | <code>float</code> | 转轴长度，单位 ft，沿用源模型。 |
| <code>density</code> | <code>float</code> | 转轴材料密度，单位 slug/ft³。 |
| <code>thrust_coefficients</code> | <code>list[float]</code> | 由参考 RPM 计算推力的多项式系数，最高次在前。 |
| <code>throttle_coefficients</code> | <code>list[float]</code> | 由有效油门计算参考 RPM 的多项式系数，最高次在前。 |
| <code>lag</code> | <code>FirstOrderEngineLagConfig \| EngineLagConfig</code> | 油门指令到有效油门的滞后，默认一阶，可选择原二阶。 |
| <code>engl_pos</code> | <code>list[float]</code> | 左发安装位置，单位 m，机体三元素。 |
| <code>engr_pos</code> | <code>list[float]</code> | 右发安装位置，单位 m，机体三元素。 |
| <code>engl_ang</code> | <code>list[float]</code> | 左发 <code>[roll, pitch, yaw]</code> 安装角，单位 deg。 |
| <code>engr_ang</code> | <code>list[float]</code> | 右发 <code>[roll, pitch, yaw]</code> 安装角，单位 deg。 |
| <code>cg_pos</code> | <code>list[float]</code> | 重心相对机头位置，单位 m，机体三元素。 |

<a id="engineconfig-t_gain"></a>

#### `T_gain`

```python
T_gain: float = 1.0
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:246`

<a id="engineconfig-h_gain"></a>

#### `h_gain`

```python
h_gain: float = 1.0
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:247`

<a id="engineconfig-rpmref_gain"></a>

#### `RPMref_gain`

```python
RPMref_gain: float = 1.0
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:248`

<a id="engineconfig-ram_drag_coeff"></a>

#### `ram_drag_coeff`

```python
ram_drag_coeff: float = 0.01
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:249`

<a id="engineconfig-s"></a>

#### `S`

```python
S: float = 1.0
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:250`

<a id="engineconfig-shaft_diameter"></a>

#### `shaft_diameter`

```python
shaft_diameter: float = 0.75 / 12.0
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:251`

<a id="engineconfig-shaft_length"></a>

#### `shaft_length`

```python
shaft_length: float = 6.25 / 12.0
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:252`

<a id="engineconfig-density"></a>

#### `density`

```python
density: float = 15.2
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:253`

<a id="engineconfig-thrust_coefficients"></a>

#### `thrust_coefficients`

```python
thrust_coefficients: list[float] = [0.0, 0.0, 0.0, 0.41266]
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:254`

<a id="engineconfig-throttle_coefficients"></a>

#### `throttle_coefficients`

```python
throttle_coefficients: list[float] = [0.0, -0.00835, 1.19113, 31.519]
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:257`

<a id="engineconfig-lag"></a>

#### `lag`

```python
lag: FirstOrderEngineLagConfig | EngineLagConfig = FirstOrderEngineLagConfig()
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:260`

<a id="engineconfig-engl_pos"></a>

#### `engl_pos`

```python
engl_pos: list[float] = [0.0, 0.0, 0.0]
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:263`

<a id="engineconfig-engr_pos"></a>

#### `engr_pos`

```python
engr_pos: list[float] = [0.0, 0.0, 0.0]
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:264`

<a id="engineconfig-engl_ang"></a>

#### `engl_ang`

```python
engl_ang: list[float] = [0.0, 0.0, 0.0]
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:265`

<a id="engineconfig-engr_ang"></a>

#### `engr_ang`

```python
engr_ang: list[float] = [0.0, 0.0, 0.0]
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:266`

<a id="engineconfig-cg_pos"></a>

#### `cg_pos`

```python
cg_pos: list[float] = [0.0, 0.0, 0.0]
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:267`

<a id="engineconfig-validate_vector3"></a>

#### `validate_vector3`

```python
def validate_vector3(value: list[float]) -> list[float]
```

校验发动机安装位置、安装角与重心向量都是 3 个有限值。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>value</code> | <code>list[float]</code> | <code>—</code> | 待校验的机体三元素向量。 |

**返回**

| 类型                     | 说明               |
| ------------------------ | ------------------ |
| <code>list[float]</code> | 通过校验的原向量。 |

**异常**

| 类型                    | 说明                         |
| ----------------------- | ---------------------------- |
| <code>ValueError</code> | 长度不为 3，或存在非有限值。 |

实现位置：`models/fr_gtm/src/fr_gtm/config.py:269`

<a id="engineconfig-validate_polynomial"></a>

#### `validate_polynomial`

```python
def validate_polynomial(value: list[float]) -> list[float]
```

校验推力与参考转速多项式都是 4 个有限系数（最高次在前）。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>value</code> | <code>list[float]</code> | <code>—</code> | 待校验的多项式系数列表。 |

**返回**

| 类型                     | 说明                   |
| ------------------------ | ---------------------- |
| <code>list[float]</code> | 通过校验的原系数列表。 |

**异常**

| 类型                    | 说明                         |
| ----------------------- | ---------------------------- |
| <code>ValueError</code> | 长度不为 4，或存在非有限值。 |

实现位置：`models/fr_gtm/src/fr_gtm/config.py:296`

实现位置：`models/fr_gtm/src/fr_gtm/config.py:224`

<a id="enginelagconfig"></a>

### `EngineLagConfig`

```python
class EngineLagConfig(BaseModel)
```

原始 NASA 缩比 GTM 的 JetCat P70 二阶油门滞后。

状态空间为 `ẋ_e = (A x_e + B δ_c) / c`、`δ = C x_e`，其中 `δ_c` 是钳位后的油门指令百分比，`δ` 是有效油门百分比，`c` 是时间尺度系数。矩阵按行优先展开存放：`state_matrix` 是 `[a11, a12, a21, a22]`。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>model</code> | <code>Literal['second_order']</code> | 配置模型标识 <code>second_order</code>。 |
| <code>state_matrix</code> | <code>list[float]</code> | 状态矩阵 <code>A</code> 的行优先展开，四元素。 |
| <code>input_matrix</code> | <code>list[float]</code> | 输入矩阵 <code>B</code>，两元素。 |
| <code>output_matrix</code> | <code>list[float]</code> | 输出矩阵 <code>C</code>，两元素。 |
| <code>time_scale</code> | <code>float</code> | 时间尺度系数，必须为正；<code>A</code> 与 <code>B</code> 同时除以它。 |
| <code>command_lower</code> | <code>float</code> | 油门指令下限，单位 %。 |
| <code>command_upper</code> | <code>float</code> | 油门指令上限，单位 %，必须大于下限。 |

> [!NOTE]
>
> 默认矩阵取自 `gtm_design/gtm_design.slx` 的 `Left_Engine / Jetcat P70` `Throttle Lag` 子系统，直流增益为 1，因此静态映射的输入与输出都是有效油门百分比。`time_scale` 在 fullscale 与 scale 下都取 1，两侧滞后动态相同，不按几何扩比因子缩放。

<a id="enginelagconfig-model"></a>

#### `model`

```python
model: Literal['second_order'] = 'second_order'
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:95`

<a id="enginelagconfig-state_matrix"></a>

#### `state_matrix`

```python
state_matrix: list[float] = [-1.336, -0.7314, 1.0, 0.0]
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:96`

<a id="enginelagconfig-input_matrix"></a>

#### `input_matrix`

```python
input_matrix: list[float] = [1.0, 0.0]
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:99`

<a id="enginelagconfig-output_matrix"></a>

#### `output_matrix`

```python
output_matrix: list[float] = [-0.1474, 0.7314]
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:100`

<a id="enginelagconfig-time_scale"></a>

#### `time_scale`

```python
time_scale: float = 1.0
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:101`

<a id="enginelagconfig-command_lower"></a>

#### `command_lower`

```python
command_lower: float = 0.0
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:102`

<a id="enginelagconfig-command_upper"></a>

#### `command_upper`

```python
command_upper: float = 100.0
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:103`

<a id="enginelagconfig-validate_lag"></a>

#### `validate_lag`

```python
def validate_lag() -> 'EngineLagConfig'
```

校验滞后矩阵形状、限幅关系与单位直流增益。

**返回**

| 类型                           | 说明                 |
| ------------------------------ | -------------------- |
| <code>'EngineLagConfig'</code> | 通过校验的自身实例。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>ValueError</code> | 矩阵长度或有限性不合法、指令下限不低于上限、状态矩阵 奇异，或直流增益不为 1。 |

实现位置：`models/fr_gtm/src/fr_gtm/config.py:105`

<a id="enginelagconfig-trim_map"></a>

#### `trim_map`

```python
trim_map: tuple[float, float]
```

`-A⁻¹ B`：把有效油门映射到配平一致状态的两位向量。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>tuple[float, float]</code> | <code>(m1, m2)</code>，满足 <code>x_{e,★} = (m1, m2) · δ_★</code>。 |

**异常**

| 类型                    | 说明                           |
| ----------------------- | ------------------------------ |
| <code>ValueError</code> | 状态矩阵奇异，配平状态不唯一。 |

实现位置：`models/fr_gtm/src/fr_gtm/config.py:134`

<a id="enginelagconfig-dc_gain"></a>

#### `dc_gain`

```python
dc_gain: float
```

`C (-A⁻¹ B)`，二阶滞后从有效油门到有效油门的直流增益。

**返回**

| 类型               | 说明                                                  |
| ------------------ | ----------------------------------------------------- |
| <code>float</code> | 直流增益，必须为 1 才使有效油门在配平时等于指令油门。 |

实现位置：`models/fr_gtm/src/fr_gtm/config.py:152`

<a id="enginelagconfig-trim_state"></a>

#### `trim_state`

```python
def trim_state(throttle: float) -> tuple[float, float]
```

返回有效油门为 `throttle` 时的配平一致滞后状态。

把两个内部状态都置零会人为制造一段推力暂态，因此任何非零油门初值都必须用本函数给出 `x_{e,★}`。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>throttle</code> | <code>float</code> | <code>—</code> | 配平有效油门百分比。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>tuple[float, float]</code> | <code>x_{e,★} = -A⁻¹ B δ_★</code>，两位内部状态。 |

实现位置：`models/fr_gtm/src/fr_gtm/config.py:163`

实现位置：`models/fr_gtm/src/fr_gtm/config.py:72`

<a id="firstorderenginelagconfig"></a>

### `FirstOrderEngineLagConfig`

```python
class FirstOrderEngineLagConfig(BaseModel)
```

一阶有效油门滞后，默认时间常数为 1.5 s。

指令先限幅，再通过 `τ δ̇ = δ_c − δ` 驱动有效油门状态。全尺寸和缩比使用相同时间常数；这是可选近似模型，不是 JetCat 的辨识结果。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>model</code> | <code>Literal['first_order']</code> | 配置模型标识 <code>first_order</code>。 |
| <code>time_constant_s</code> | <code>float</code> | 正且有限的时间常数，单位 s。 |
| <code>command_lower</code> | <code>float</code> | 指令下限，单位 %。 |
| <code>command_upper</code> | <code>float</code> | 指令上限，单位 %。 |

<a id="firstorderenginelagconfig-model"></a>

#### `model`

```python
model: Literal['first_order'] = 'first_order'
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:193`

<a id="firstorderenginelagconfig-time_constant_s"></a>

#### `time_constant_s`

```python
time_constant_s: float = 1.5
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:194`

<a id="firstorderenginelagconfig-command_lower"></a>

#### `command_lower`

```python
command_lower: float = 0.0
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:195`

<a id="firstorderenginelagconfig-command_upper"></a>

#### `command_upper`

```python
command_upper: float = 100.0
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:196`

<a id="firstorderenginelagconfig-validate_limits"></a>

#### `validate_limits`

```python
def validate_limits() -> 'FirstOrderEngineLagConfig'
```

校验指令下限低于上限。

**返回**

| 类型                                     | 说明             |
| ---------------------------------------- | ---------------- |
| <code>'FirstOrderEngineLagConfig'</code> | 通过校验的配置。 |

**异常**

| 类型                    | 说明             |
| ----------------------- | ---------------- |
| <code>ValueError</code> | 下限不低于上限。 |

实现位置：`models/fr_gtm/src/fr_gtm/config.py:198`

<a id="firstorderenginelagconfig-trim_state"></a>

#### `trim_state`

```python
def trim_state(throttle: float) -> tuple[float]
```

返回指定有效油门的配平状态。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>throttle</code> | <code>float</code> | <code>—</code> | 有效油门百分比，应在配置的指令范围内。 |

**返回**

| 类型                      | 说明                           |
| ------------------------- | ------------------------------ |
| <code>tuple[float]</code> | 仅包含有效油门的一维状态元组。 |

实现位置：`models/fr_gtm/src/fr_gtm/config.py:212`

实现位置：`models/fr_gtm/src/fr_gtm/config.py:180`

<a id="gtmconfig"></a>

### `GTMConfig`

```python
class GTMConfig(BaseModel)
```

按缩比/构型选择一致派生的顶层 GTM 配置。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>is_fullscale</code> | <code>bool</code> | 是否使用全尺寸飞机参数。 |
| <code>mode</code> | <code>Mode</code> | 襟翼与起落架气动构型。 |
| <code>aircraft</code> | <code>AircraftConfig</code> | 标称几何与质量特性。 |
| <code>wind</code> | <code>WindConfig</code> | 风切变与 Dryden 标定值。 |
| <code>ground</code> | <code>GroundContactConfig</code> | 跑道接触子系统配置。 |
| <code>uncertainty</code> | <code>UncertaintyConfig</code> | 质量与惯量不确定性标称值。 |
| <code>engine</code> | <code>EngineConfig</code> | 双发推力与陀螺力矩配置。 |
| <code>actuator</code> | <code>ActuatorConfig</code> | 作动器动力学限幅。 |
| <code>aero</code> | <code>AeroConfig</code> | 气动表与力/力矩几何。 |
| <code>sensor</code> | <code>SensorConfig</code> | 传感器误差配置。 |

> [!NOTE]
>
> 切换全尺寸/缩比模型或襟翼/起落架构型时，应调用 `default` 而不是独立构造嵌套配置；几何、发动机、作动器、传感器与气动资源都由该选择耦合决定。`is_fullscale` 与 `mode` 属于编译期配置，运行时参数 `p` 无法覆盖它们。

<a id="gtmconfig-is_fullscale"></a>

#### `is_fullscale`

```python
is_fullscale: bool = True
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:701`

<a id="gtmconfig-mode"></a>

#### `mode`

```python
mode: Mode = Mode.NORMAL
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:702`

<a id="gtmconfig-aircraft"></a>

#### `aircraft`

```python
aircraft: AircraftConfig = _build_aircraft_config(True)
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:703`

<a id="gtmconfig-wind"></a>

#### `wind`

```python
wind: WindConfig = WindConfig()
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:706`

<a id="gtmconfig-ground"></a>

#### `ground`

```python
ground: GroundContactConfig = _build_ground_config(True, _build_aircraft_config(True))
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:707`

<a id="gtmconfig-uncertainty"></a>

#### `uncertainty`

```python
uncertainty: UncertaintyConfig = _build_uncertainty_config(_build_aircraft_config(True))
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:710`

<a id="gtmconfig-engine"></a>

#### `engine`

```python
engine: EngineConfig = _build_engine_config(True, _build_aircraft_config(True))
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:713`

<a id="gtmconfig-actuator"></a>

#### `actuator`

```python
actuator: ActuatorConfig = _build_actuator_config(True)
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:716`

<a id="gtmconfig-aero"></a>

#### `aero`

```python
aero: AeroConfig = _build_aero_config(_build_aircraft_config(True))
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:719`

<a id="gtmconfig-sensor"></a>

#### `sensor`

```python
sensor: SensorConfig = _build_sensor_config(True)
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:722`

<a id="gtmconfig-default"></a>

#### `default`

```python
def default(is_fullscale: bool = True, mode: Mode | str = Mode.NORMAL, *, data_path: str | Path | None = None, enable_ground: bool = False) -> 'GTMConfig'
```

创建按选择一致派生的默认 GTM 配置。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>is_fullscale</code> | <code>bool</code> | <code>True</code> | 为 <code>True</code> 时使用全尺寸飞机参数，否则使用缩比模型参数。 |
| <code>mode</code> | <code>Mode \| str</code> | <code>Mode.NORMAL</code> | 襟翼与起落架气动构型。 |
| <code>data_path</code> | <code>str \| Path \| None</code> | <code>None</code> | 可选的 <code>aero_tables.npz</code> 路径或其所在目录。 |
| <code>enable_ground</code> | <code>bool</code> | <code>False</code> | 是否实例化固定翼跑道接触子系统。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>'GTMConfig'</code> | 几何、发动机、作动器、传感器与气动表已按 <code>is_fullscale</code> 和 <code>mode</code> 一致派生的配置对象。 |

```python
from fr_gtm import GTMConfig, Mode

cfg = GTMConfig.default(is_fullscale=True, mode=Mode.NORMAL)
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:724`

<a id="gtmconfig-from_toml"></a>

#### `from_toml`

```python
def from_toml(path: str | Path) -> 'GTMConfig'
```

从 TOML 文件加载默认 GTM 配置并叠加稀疏覆盖。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>path</code> | <code>str \| Path</code> | <code>—</code> | TOML 文件路径。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>'GTMConfig'</code> | 以 <code>default</code> 为基线，叠加文件中 <code>aircraft</code>、<code>wind</code>、 <code>ground</code>、<code>uncertainty</code>、<code>engine</code>、<code>actuator</code>、<code>aero</code>、<code>sensor</code> 小节后的配置。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>ValueError</code> | 文件仍包含已移除的 <code>trim_model_type</code> 键时抛出。 |

> [!NOTE]
>
> `aero.data_path` 的相对路径按 TOML 文件所在目录解析；修改 `aircraft` 小节会重新派生发动机、不确定性与气动表配置。

实现位置：`models/fr_gtm/src/fr_gtm/config.py:771`

实现位置：`models/fr_gtm/src/fr_gtm/config.py:679`

<a id="mode"></a>

### `Mode`

```python
class Mode(str, Enum)
```

GTM 襟翼与起落架气动构型。

**属性**

| 名称                             | 类型 | 说明                           |
| -------------------------------- | ---- | ------------------------------ |
| <code>NORMAL</code>              | —    | 光洁构型，无襟翼、起落架收起。 |
| <code>HALF_FLAP_GEAR_UP</code>   | —    | 半襟翼、起落架收起。           |
| <code>FULL_FLAP_GEAR_UP</code>   | —    | 全襟翼、起落架收起。           |
| <code>FULL_FLAP_GEAR_DOWN</code> | —    | 全襟翼、起落架放下。           |

<a id="mode-normal"></a>

#### `NORMAL`

```python
NORMAL = 'normal'
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:38`

<a id="mode-half_flap_gear_up"></a>

#### `HALF_FLAP_GEAR_UP`

```python
HALF_FLAP_GEAR_UP = '0.5_flap_gear_up'
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:39`

<a id="mode-full_flap_gear_up"></a>

#### `FULL_FLAP_GEAR_UP`

```python
FULL_FLAP_GEAR_UP = '1_flap_gear_up'
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:40`

<a id="mode-full_flap_gear_down"></a>

#### `FULL_FLAP_GEAR_DOWN`

```python
FULL_FLAP_GEAR_DOWN = '1_flap_gear_down'
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:41`

实现位置：`models/fr_gtm/src/fr_gtm/config.py:28`

<a id="sensorconfig"></a>

### `SensorConfig`

```python
class SensorConfig(BaseModel)
```

传感器输出向量的 GTM 传感器误差配置。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>gamma</code> | <code>SensorSingleConfig</code> | 航迹角通道误差，单位 deg。 |
| <code>alpha</code> | <code>SensorSingleConfig</code> | 迎角通道误差，单位 deg。 |
| <code>beta</code> | <code>SensorSingleConfig</code> | 侧滑角通道误差，单位 deg。 |
| <code>V</code> | <code>SensorSingleConfig</code> | 真空速通道误差，单位 m/s。 |
| <code>altitude</code> | <code>SensorSingleConfig</code> | 高度通道误差，单位 m。 |
| <code>phi</code> | <code>SensorSingleConfig</code> | 滚转角通道误差，单位 deg。 |
| <code>theta</code> | <code>SensorSingleConfig</code> | 俯仰角通道误差，单位 deg。 |
| <code>psi</code> | <code>SensorSingleConfig</code> | 偏航角通道误差，单位 deg。 |
| <code>p</code> | <code>SensorSingleConfig</code> | 滚转角速率通道误差，单位 deg/s。 |
| <code>q</code> | <code>SensorSingleConfig</code> | 俯仰角速率通道误差，单位 deg/s。 |
| <code>r</code> | <code>SensorSingleConfig</code> | 偏航角速率通道误差，单位 deg/s。 |
| <code>nz</code> | <code>SensorSingleConfig</code> | 法向过载通道误差，无量纲。 |
| <code>qbar</code> | <code>SensorSingleConfig</code> | 动压通道误差，单位 Pa。 |
| <code>elevator</code> | <code>SensorSingleConfig</code> | 升降舵位置通道误差，单位 deg。 |
| <code>aileron</code> | <code>SensorSingleConfig</code> | 副翼位置通道误差，单位 deg。 |
| <code>rudder</code> | <code>SensorSingleConfig</code> | 方向舵位置通道误差，单位 deg。 |

> [!NOTE]
>
> 各通道误差按 `bias + scale * clean + noise * noise_std` 施加，其中 `noise` 是外部输入的标准化噪声。

<a id="sensorconfig-gamma"></a>

#### `gamma`

```python
gamma: SensorSingleConfig = SensorSingleConfig(noise_std=0.125)
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:376`

<a id="sensorconfig-alpha"></a>

#### `alpha`

```python
alpha: SensorSingleConfig = SensorSingleConfig(noise_std=0.125)
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:379`

<a id="sensorconfig-beta"></a>

#### `beta`

```python
beta: SensorSingleConfig = SensorSingleConfig(noise_std=0.125)
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:382`

<a id="sensorconfig-v"></a>

#### `V`

```python
V: SensorSingleConfig = SensorSingleConfig(noise_std=0.5)
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:385`

<a id="sensorconfig-altitude"></a>

#### `altitude`

```python
altitude: SensorSingleConfig = SensorSingleConfig(noise_std=3.0)
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:388`

<a id="sensorconfig-phi"></a>

#### `phi`

```python
phi: SensorSingleConfig = SensorSingleConfig(noise_std=0.125)
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:391`

<a id="sensorconfig-theta"></a>

#### `theta`

```python
theta: SensorSingleConfig = SensorSingleConfig(noise_std=0.125)
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:394`

<a id="sensorconfig-psi"></a>

#### `psi`

```python
psi: SensorSingleConfig = SensorSingleConfig(noise_std=0.125)
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:397`

<a id="sensorconfig-p"></a>

#### `p`

```python
p: SensorSingleConfig = SensorSingleConfig(noise_std=0.5)
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:400`

<a id="sensorconfig-q"></a>

#### `q`

```python
q: SensorSingleConfig = SensorSingleConfig(noise_std=0.5)
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:403`

<a id="sensorconfig-r"></a>

#### `r`

```python
r: SensorSingleConfig = SensorSingleConfig(noise_std=0.5)
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:406`

<a id="sensorconfig-nz"></a>

#### `nz`

```python
nz: SensorSingleConfig = SensorSingleConfig(noise_std=0.015)
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:409`

<a id="sensorconfig-qbar"></a>

#### `qbar`

```python
qbar: SensorSingleConfig = SensorSingleConfig(noise_std=Pressure.psi_to_pa(0.00028))
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:412`

<a id="sensorconfig-elevator"></a>

#### `elevator`

```python
elevator: SensorSingleConfig = SensorSingleConfig(noise_std=0.01)
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:417`

<a id="sensorconfig-aileron"></a>

#### `aileron`

```python
aileron: SensorSingleConfig = SensorSingleConfig(noise_std=0.01)
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:420`

<a id="sensorconfig-rudder"></a>

#### `rudder`

```python
rudder: SensorSingleConfig = SensorSingleConfig(noise_std=0.01)
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:423`

实现位置：`models/fr_gtm/src/fr_gtm/config.py:350`

<a id="sensorsingleconfig"></a>

### `SensorSingleConfig`

```python
class SensorSingleConfig(BaseModel)
```

单个传感器通道的偏置、比例与白噪声标准差。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>bias</code> | <code>float</code> | 加性偏置，单位与对应物理量一致。 |
| <code>scale</code> | <code>float</code> | 乘性比例系数。 |
| <code>noise_std</code> | <code>float</code> | 白噪声标准差，单位与对应物理量一致，必须非负。 |

> [!NOTE]
>
> `bias`、`scale` 与 `noise_std` 都必须是有限值。

<a id="sensorsingleconfig-bias"></a>

#### `bias`

```python
bias: float = 0.0
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:330`

<a id="sensorsingleconfig-scale"></a>

#### `scale`

```python
scale: float = 1.0
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:331`

<a id="sensorsingleconfig-noise_std"></a>

#### `noise_std`

```python
noise_std: float = 0.0
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:332`

<a id="sensorsingleconfig-validate_finite"></a>

#### `validate_finite`

```python
def validate_finite() -> 'SensorSingleConfig'
```

校验偏置、比例与噪声标准差三个字段都是有限值。

**返回**

| 类型                              | 说明                 |
| --------------------------------- | -------------------- |
| <code>'SensorSingleConfig'</code> | 通过校验的自身实例。 |

**异常**

| 类型                    | 说明                 |
| ----------------------- | -------------------- |
| <code>ValueError</code> | 任一字段不是有限值。 |

实现位置：`models/fr_gtm/src/fr_gtm/config.py:334`

实现位置：`models/fr_gtm/src/fr_gtm/config.py:318`

<a id="uncertaintyconfig"></a>

### `UncertaintyConfig`

```python
class UncertaintyConfig(BaseModel)
```

运行时摄动使用的标称全尺寸/缩比质量特性。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>w0</code> | <code>float</code> | 标称重量，单位 N，必须为正。 |
| <code>Ixx0</code> | <code>float</code> | 绕机体 x 轴的标称转动惯量，单位 kg·m²，必须为正。 |
| <code>Iyy0</code> | <code>float</code> | 绕机体 y 轴的标称转动惯量，单位 kg·m²，必须为正。 |
| <code>Izz0</code> | <code>float</code> | 绕机体 z 轴的标称转动惯量，单位 kg·m²，必须为正。 |
| <code>Ixz0</code> | <code>float</code> | 惯性积 Ixz，单位 kg·m²。 |
| <code>Iyz0</code> | <code>float</code> | 惯性积 Iyz，单位 kg·m²。 |
| <code>Ixy0</code> | <code>float</code> | 惯性积 Ixy，单位 kg·m²。 |
| <code>gravity_acc</code> | <code>float</code> | 重力加速度，单位 m/s²，必须为正。 |

> [!NOTE]
>
> 惯性积保留源模型的符号约定；Mass Block 会把这份六元表示转换为对称的 FRD 惯量张量。

<a id="uncertaintyconfig-w0"></a>

#### `w0`

```python
w0: float = Force.lbf_to_n(185000.0)
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:62`

<a id="uncertaintyconfig-ixx0"></a>

#### `Ixx0`

```python
Ixx0: float = Inertia.slug_ft2_to_kg_m2(1770000.0)
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:63`

<a id="uncertaintyconfig-iyy0"></a>

#### `Iyy0`

```python
Iyy0: float = Inertia.slug_ft2_to_kg_m2(5680000.0)
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:64`

<a id="uncertaintyconfig-izz0"></a>

#### `Izz0`

```python
Izz0: float = Inertia.slug_ft2_to_kg_m2(7270000.0)
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:65`

<a id="uncertaintyconfig-ixz0"></a>

#### `Ixz0`

```python
Ixz0: float = Inertia.slug_ft2_to_kg_m2(160000.0)
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:66`

<a id="uncertaintyconfig-iyz0"></a>

#### `Iyz0`

```python
Iyz0: float = 0.0
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:67`

<a id="uncertaintyconfig-ixy0"></a>

#### `Ixy0`

```python
Ixy0: float = 0.0
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:68`

<a id="uncertaintyconfig-gravity_acc"></a>

#### `gravity_acc`

```python
gravity_acc: float = 9.80665
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:69`

实现位置：`models/fr_gtm/src/fr_gtm/config.py:44`

<a id="windconfig"></a>

### `WindConfig`

```python
class WindConfig(BaseModel)
```

编译期风切变与 Dryden 标定值。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>runway_altitude</code> | <code>float</code> | 风切变使用的跑道高度，单位 m。 |
| <code>wind_speed_low</code> | <code>float</code> | 低空风强度，单位 m/s，必须为正。 |
| <code>scale_length_high</code> | <code>float</code> | 高空尺度长度，单位 m，必须为正。 |
| <code>noise_sample_time</code> | <code>float</code> | 噪声采样时间，单位 s，必须为正。 |

> [!NOTE]
>
> 平均风速、风向与湍流强度仍是运行时参数；风向在公开模型中统一使用弧度。

<a id="windconfig-runway_altitude"></a>

#### `runway_altitude`

```python
runway_altitude: float = 0.0
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:590`

<a id="windconfig-wind_speed_low"></a>

#### `wind_speed_low`

```python
wind_speed_low: float = 15.0
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:591`

<a id="windconfig-scale_length_high"></a>

#### `scale_length_high`

```python
scale_length_high: float = 533.4
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:592`

<a id="windconfig-noise_sample_time"></a>

#### `noise_sample_time`

```python
noise_sample_time: float = 0.1
```

实现位置：`models/fr_gtm/src/fr_gtm/config.py:593`

实现位置：`models/fr_gtm/src/fr_gtm/config.py:576`
