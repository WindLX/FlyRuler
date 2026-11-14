# fr_quad

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

FlyRuler X 型四旋翼被控对象的公开 API。

该包把标准六自由度刚体与实测电机/螺旋桨标定表、二次偏航反扭矩、NED 风、柔性地面接触、运行时不确定度与确定性传感器向量模型组合在一起。坐标使用NED/FRD，四元数为 scalar-first `[w, x, y, z]`（body 相对 NED），旋翼索引数组固定使用 `FR, RL, FL, RR` 顺序。

## 公开成员

| 名称 | 类型 | 定义位置 |
| --- | --- | --- |
| [`ExternalWind`](blocks/wind.md#externalwind) | 函数 | [fr_quad.blocks.wind](blocks/wind.md) |
| [`GroundContact`](#groundcontact) | 函数 | 本页 |
| [`GroundContactConfig`](#groundcontactconfig) | 类 | 本页 |
| [`GroundContactPointConfig`](#groundcontactpointconfig) | 类 | 本页 |
| [`MassProperties`](blocks/mass.md#massproperties) | 函数 | [fr_quad.blocks.mass](blocks/mass.md) |
| [`QuadRotorAerodynamics`](blocks/rotor.md#quadrotoraerodynamics) | 函数 | [fr_quad.blocks.rotor](blocks/rotor.md) |
| [`QuadRotorConfig`](config.md#quadrotorconfig) | 类 | [fr_quad.config](config.md) |
| [`QuadRotorMotor`](blocks/rotor.md#quadrotormotor) | 函数 | [fr_quad.blocks.rotor](blocks/rotor.md) |
| [`QuadSensor`](blocks/sensor.md#quadsensor) | 函数 | [fr_quad.blocks.sensor](blocks/sensor.md) |
| [`QuadSystem`](system.md#quadsystem) | 函数 | [fr_quad.system](system.md) |
| [`SensorNoiseConfig`](config.md#sensornoiseconfig) | 类 | [fr_quad.config](config.md) |
| [`UncertaintyConfig`](config.md#uncertaintyconfig) | 类 | [fr_quad.config](config.md) |
| [`build_initial_state`](system.md#build_initial_state) | 函数 | [fr_quad.system](system.md) |
| [`load_config`](config.md#load_config) | 函数 | [fr_quad.config](config.md) |

## 定义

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

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/ground_contact.py:331`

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
friction_velocity_scale: float = 0.1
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

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/ground_contact.py:68`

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
rolling_resistance_coefficient: float = 0.02
```

滚动阻力系数，默认 0.02，必须非负。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/ground_contact.py:23`

<a id="groundcontactpointconfig-lateral_friction_coefficient"></a>

#### `lateral_friction_coefficient`

```python
lateral_friction_coefficient: float = 0.5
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

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/ground_contact.py:12`
