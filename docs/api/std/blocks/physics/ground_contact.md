# fly_ruler_std.blocks.physics.ground_contact

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

平直 NED 地面上的刚体接触点模型。

## 公开成员

| 名称                                                    | 类型 | 定义位置 |
| ------------------------------------------------------- | ---- | -------- |
| [`GroundContactPointConfig`](#groundcontactpointconfig) | 类   | 本页     |
| [`GroundContactConfig`](#groundcontactconfig)           | 类   | 本页     |
| [`solve_static_ground_pose`](#solve_static_ground_pose) | 函数 | 本页     |
| [`GroundContactPoint`](#groundcontactpoint)             | 函数 | 本页     |
| [`GroundPlaneParameters`](#groundplaneparameters)       | 函数 | 本页     |
| [`GroundContact`](#groundcontact)                       | 函数 | 本页     |

## 定义

<a id="groundcontactpointconfig"></a>

### `GroundContactPointConfig`

```python
class GroundContactPointConfig(BaseModel)
```

相对质心（FRD 机体系）的一个轮、滑橇或着陆接触点。

<a id="groundcontactpointconfig-name"></a>

#### `name`

```python
name: str
```

接触点名称，必须是合法的 FlyRuler 组件名。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/ground_contact.py:15`

<a id="groundcontactpointconfig-point_body"></a>

#### `point_body`

```python
point_body: list[float]
```

接触点在 FRD 机体系下的坐标 `[x, y, z]`，单位 m。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/ground_contact.py:17`

<a id="groundcontactpointconfig-normal_stiffness"></a>

#### `normal_stiffness`

```python
normal_stiffness: float
```

法向接触刚度，必须为正数，单位 N/m。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/ground_contact.py:19`

<a id="groundcontactpointconfig-normal_damping"></a>

#### `normal_damping`

```python
normal_damping: float
```

法向接触阻尼，必须非负。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/ground_contact.py:21`

<a id="groundcontactpointconfig-rolling_resistance_coefficient"></a>

#### `rolling_resistance_coefficient`

```python
rolling_resistance_coefficient: float
```

滚动阻力系数，默认 0.02，必须非负。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/ground_contact.py:23`

<a id="groundcontactpointconfig-lateral_friction_coefficient"></a>

#### `lateral_friction_coefficient`

```python
lateral_friction_coefficient: float
```

侧向摩擦系数，默认 0.5，必须非负。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/ground_contact.py:25`

<a id="groundcontactpointconfig-max_normal_force"></a>

#### `max_normal_force`

```python
max_normal_force: float
```

法向力上限，必须为正数，单位 N。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/ground_contact.py:27`

<a id="groundcontactpointconfig-validate_name"></a>

#### `validate_name`

```python
def validate_name(value: str) -> str
```

校验接触点名称是合法的 FlyRuler 组件名。

**参数**

| 名称               | 类型             | 默认值         | 说明           |
| ------------------ | ---------------- | -------------- | -------------- |
| <code>value</code> | <code>str</code> | <code>—</code> | 待校验的名称。 |

**返回**

| 类型             | 说明                       |
| ---------------- | -------------------------- |
| <code>str</code> | 校验通过后原样返回的名称。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>ValueError</code> | 名称不匹配 <code>[A-Za-z_][A-Za-z0-9_]*</code> 时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/ground_contact.py:30`

<a id="groundcontactpointconfig-validate_point_body"></a>

#### `validate_point_body`

```python
def validate_point_body(value: list[float]) -> list[float]
```

校验接触点坐标是 3 个有限浮点数。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>value</code> | <code>list[float]</code> | <code>—</code> | 待校验的 FRD 坐标列表。 |

**返回**

| 类型                     | 说明                                        |
| ------------------------ | ------------------------------------------- |
| <code>list[float]</code> | list[float]: 校验通过后原样返回的坐标列表。 |

**异常**

| 类型                    | 说明                                  |
| ----------------------- | ------------------------------------- |
| <code>ValueError</code> | 元素个数不是 3 或存在非有限值时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/ground_contact.py:48`

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/ground_contact.py:12`

<a id="groundcontactconfig"></a>

### `GroundContactConfig`

```python
class GroundContactConfig(BaseModel)
```

平直地面子系统的编译期开关与接触数据。

<a id="groundcontactconfig-enabled"></a>

#### `enabled`

```python
enabled: bool = False
```

是否启用地面接触，为 `False` 时法向力与接触计数恒为 0。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/ground_contact.py:71`

<a id="groundcontactconfig-ground_down"></a>

#### `ground_down`

```python
ground_down: float = 0.0
```

地面在 NED 系下的 Down 坐标，单位 m。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/ground_contact.py:73`

<a id="groundcontactconfig-friction_velocity_scale"></a>

#### `friction_velocity_scale`

```python
friction_velocity_scale: float
```

摩擦速度正则化尺度，必须为正数，单位 m/s。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/ground_contact.py:75`

<a id="groundcontactconfig-contacts"></a>

#### `contacts`

```python
contacts: list[GroundContactPointConfig]
```

接触点配置列表，至少一个且名称互不重复。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/ground_contact.py:77`

<a id="groundcontactconfig-validate_ground"></a>

#### `validate_ground`

```python
def validate_ground() -> 'GroundContactConfig'
```

校验地面标量有限、接触点非空且名称唯一。

**返回**

| 类型                               | 说明                       |
| ---------------------------------- | -------------------------- |
| <code>'GroundContactConfig'</code> | 校验通过后的配置对象自身。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>ValueError</code> | <code>ground_down</code> 非有限、接触点为空或名称重复时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/ground_contact.py:80`

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/ground_contact.py:68`

<a id="solve_static_ground_pose"></a>

### `solve_static_ground_pose`

```python
def solve_static_ground_pose(cfg: GroundContactConfig, weight: float) -> np.ndarray
```

求解静力支撑下的位姿。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>GroundContactConfig</code> | <code>—</code> | 地面接触配置，必须已启用且至少包含 3 个接触点。 |
| <code>weight</code> | <code>float</code> | <code>—</code> | 飞行器重量，单位 N，必须为正且有限。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>np.ndarray</code> | np.ndarray: 长度为 3 的位姿 <code>[down, roll, pitch]</code>，单位 m 与 rad。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>ValueError</code> | 未启用接触、接触点少于 3 个、重量非正、支撑多边形 退化、质心落在支撑多边形外、静载超过法向力上限、雅可比 奇异或迭代不收敛时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/ground_contact.py:100`

<a id="groundcontactpoint"></a>

### `GroundContactPoint`

```python
def GroundContactPoint(cfg: GroundContactPointConfig, friction_velocity_scale: float, enabled: bool) -> None
```

构造单个接触点的法向支撑与水平摩擦力 Block。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>GroundContactPointConfig</code> | <code>—</code> | 该接触点的几何与力学配置。 |
| <code>friction_velocity_scale</code> | <code>float</code> | <code>—</code> | 摩擦速度正则化尺度，单位 m/s。 |
| <code>enabled</code> | <code>bool</code> | <code>—</code> | 是否启用接触，为 <code>False</code> 时法向力与接触标志恒为 0。 |

> [!NOTE]
>
> 输入为质心 NED 位置 `position`、机体系速度 `velocity_body`、体到 NED 的 `dcm`、机体系角速度 `omega_body` 与地面 Down 坐标 `ground_down`。法向力由穿透量与闭合速度经刚度、阻尼计算并截断到 `max_normal_force`；摩擦力按水平速度分解为纵向滚动阻力与侧向摩擦。输出 `force_body`、`moment_body`、`penetration`、 `normal_force`、`longitudinal_force`、`lateral_force` 与 `contact`。

```python
cfg = GroundContactPointConfig(
    name="nose",
    point_body=[2.0, 0.0, 0.5],
    normal_stiffness=1.0e5,
    normal_damping=1.0e3,
    max_normal_force=1.0e5,
)
contact = GroundContactPoint(cfg, 0.1, True, name="nose")
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/ground_contact.py:209`

<a id="groundplaneparameters"></a>

### `GroundPlaneParameters`

```python
def GroundPlaneParameters(ground_down: float) -> None
```

把平直跑道位置导出为运行时参数。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>ground_down</code> | <code>float</code> | <code>—</code> | 无限水平跑道的 NED Down 坐标，单位 m。 |

> [!NOTE]
>
> 参数 `ground_down` 的默认值取入参，输出 `value` 为其信号。

```python
params = GroundPlaneParameters(0.0, name="params")
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/ground_contact.py:330`

<a id="groundcontact"></a>

### `GroundContact`

```python
def GroundContact(cfg: GroundContactConfig) -> None
```

聚合并配置任意数量的轮、滑橇或着陆接触点。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>GroundContactConfig</code> | <code>—</code> | 地面接触配置，含启用开关、摩擦尺度与接触点列表。 |

> [!NOTE]
>
> 输入为质心 NED 位置 `position`、机体系速度 `velocity_body`、体到 NED 的 `dcm` 与机体系角速度 `omega_body`。每个接触点实例以配置中的 `name` 命名。导出 `force_body`、`moment_body`、 `penetrations`、`normal_forces`、`longitudinal_forces`、 `lateral_forces` 与 `contact_count`。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/ground_contact.py:356`
