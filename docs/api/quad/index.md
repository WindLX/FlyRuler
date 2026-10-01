# fr_quad

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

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
def GroundContact(cfg: GroundContactConfig)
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

<a id="groundcontactconfig"></a>

### `GroundContactConfig`

```python
class GroundContactConfig
```

平直地面子系统的编译期开关与接触数据。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/ground_contact.py:68`

<a id="groundcontactpointconfig"></a>

### `GroundContactPointConfig`

```python
class GroundContactPointConfig
```

相对质心（FRD 机体系）的一个轮、滑橇或着陆接触点。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/ground_contact.py:12`
