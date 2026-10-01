# fr_quad.blocks

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

fr_quad 导出的可复用物理与观测块。

配置类为兼容既有建模代码在此重新导出；其定义与单位约定位于 `fr_quad.config`。

## 公开成员

| 名称 | 类型 | 定义位置 |
| --- | --- | --- |
| [`ExternalWind`](wind.md#externalwind) | 函数 | [fr_quad.blocks.wind](wind.md) |
| [`GroundContact`](#groundcontact) | 函数 | 本页 |
| [`GroundContactConfig`](#groundcontactconfig) | 类 | 本页 |
| [`GroundContactPointConfig`](#groundcontactpointconfig) | 类 | 本页 |
| [`MassProperties`](mass.md#massproperties) | 函数 | [fr_quad.blocks.mass](mass.md) |
| [`QuadRotorAerodynamics`](rotor.md#quadrotoraerodynamics) | 函数 | [fr_quad.blocks.rotor](rotor.md) |
| [`QuadRotorConfig`](../config.md#quadrotorconfig) | 类 | [fr_quad.config](../config.md) |
| [`QuadRotorMotor`](rotor.md#quadrotormotor) | 函数 | [fr_quad.blocks.rotor](rotor.md) |
| [`QuadSensor`](sensor.md#quadsensor) | 函数 | [fr_quad.blocks.sensor](sensor.md) |
| [`SensorNoiseConfig`](../config.md#sensornoiseconfig) | 类 | [fr_quad.config](../config.md) |
| [`UncertaintyConfig`](../config.md#uncertaintyconfig) | 类 | [fr_quad.config](../config.md) |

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
