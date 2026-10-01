# fly_ruler_std.blocks.physics.gravity

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

重力 Block，含常值与 WGS84 两种模型。

## 公开成员

| 名称                                              | 类型 | 定义位置 |
| ------------------------------------------------- | ---- | -------- |
| [`ConstantGravityConfig`](#constantgravityconfig) | 类   | 本页     |
| [`ConstantGravity`](#constantgravity)             | 函数 | 本页     |
| [`WGS84GravityConfig`](#wgs84gravityconfig)       | 类   | 本页     |
| [`WGS84Gravity`](#wgs84gravity)                   | 函数 | 本页     |

## 定义

<a id="constantgravityconfig"></a>

### `ConstantGravityConfig`

```python
class ConstantGravityConfig(BaseModel)
```

常值重力模型的编译期配置。

<a id="constantgravityconfig-g0"></a>

#### `g0`

```python
g0: float = 9.80665
```

重力加速度常数，单位 m/s^2，默认 9.80665。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/gravity.py:12`

<a id="constantgravityconfig-enable_external_mass"></a>

#### `enable_external_mass`

```python
enable_external_mass: bool = False
```

质量是否由外部输入提供，为 `False` 时声明为参数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/gravity.py:14`

<a id="constantgravityconfig-mass"></a>

#### `mass`

```python
mass: list[float]
```

飞行器质量向量，单位 kg，仅在质量为参数时使用。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/gravity.py:18`

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/gravity.py:9`

<a id="constantgravity"></a>

### `ConstantGravity`

```python
def ConstantGravity(cfg: ConstantGravityConfig = _DEFAULT_CONSTANT_GRAVITY_CONFIG)
```

构造 NED 系下的常值重力模型。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>ConstantGravityConfig</code> | <code>_DEFAULT_CONSTANT_GRAVITY_CONFIG</code> | 重力配置，给出 <code>g0</code>、质量来源与质量取值。 |

> [!NOTE]
>
> 输出 `g_ned` 为 NED 系重力力矢量 `[0, 0, mass * g0]`，单位 N；参数 `g0` 为重力加速度。`cfg.enable_external_mass` 为 `True` 时质量来自输入 `mass`，否则来自参数 `mass`。效应 `gravity_norm` 记录重力大小。

```python
@fr.system
def Sys():
    gravity = ConstantGravity(name="gravity")
    fr.export(g_ned=gravity.g_ned)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/gravity.py:25`

<a id="wgs84gravityconfig"></a>

### `WGS84GravityConfig`

```python
class WGS84GravityConfig(BaseModel)
```

WGS84 重力模型的编译期配置。

<a id="wgs84gravityconfig-enable_external_mass"></a>

#### `enable_external_mass`

```python
enable_external_mass: bool = False
```

质量是否由外部输入提供，为 `False` 时声明为参数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/gravity.py:75`

<a id="wgs84gravityconfig-mass"></a>

#### `mass`

```python
mass: list[float]
```

飞行器质量向量，单位 kg，仅在质量为参数时使用。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/gravity.py:79`

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/gravity.py:72`

<a id="wgs84gravity"></a>

### `WGS84Gravity`

```python
def WGS84Gravity(cfg: WGS84GravityConfig = _DEFAULT_WGS84_GRAVITY_CONFIG)
```

构造带高度修正的 WGS84 Somigliana 重力模型。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>WGS84GravityConfig</code> | <code>_DEFAULT_WGS84_GRAVITY_CONFIG</code> | 重力配置，给出质量来源与质量取值。 |

> [!NOTE]
>
> 输入 `lla` 为大地坐标 `[纬度, 经度, 高度]`，单位 deg,deg,m；输出 `g_ned` 为 NED 系重力力矢量，单位 N。模型先按 Somigliana 公式由纬度计算海平面重力，再按 `(re / (re + h))^2` 做反平方高度修正。质量来自输入或参数 `mass`。

```python
@fr.system
def Sys():
    lla = fr.input("lla", (3,))
    gravity = WGS84Gravity(name="gravity")
    lla >> gravity.lla
    fr.export(g_ned=gravity.g_ned)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/gravity.py:86`
