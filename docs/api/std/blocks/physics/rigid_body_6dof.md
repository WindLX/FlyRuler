# fly_ruler_std.blocks.physics.rigid_body_6dof

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

支持四元数或旋转矩阵姿态存储的六自由度刚体。

## 公开成员

| 名称                                                  | 类型 | 定义位置 |
| ----------------------------------------------------- | ---- | -------- |
| [`RigidBody6DOFConfig`](#rigidbody6dofconfig)         | 类   | 本页     |
| [`RigidBody6DOFQuaternion`](#rigidbody6dofquaternion) | 函数 | 本页     |
| [`RigidBody6DOFMatrix`](#rigidbody6dofmatrix)         | 函数 | 本页     |

## 定义

<a id="rigidbody6dofconfig"></a>

### `RigidBody6DOFConfig`

```python
class RigidBody6DOFConfig(BaseModel)
```

六自由度刚体的编译期配置。

<a id="rigidbody6dofconfig-enable_external_mass"></a>

#### `enable_external_mass`

```python
enable_external_mass: bool = False
```

质量、惯量与惯量逆是否由外部输入提供。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/rigid_body_6dof.py:17`

<a id="rigidbody6dofconfig-enable_geodetic_output"></a>

#### `enable_geodetic_output`

```python
enable_geodetic_output: bool = True
```

是否声明 `ref_lla` 参数与 `pos_lla` 输出。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/rigid_body_6dof.py:19`

<a id="rigidbody6dofconfig-ref_lla"></a>

#### `ref_lla`

```python
ref_lla: list[float]
```

参考大地坐标 `[纬度, 经度, 高度]`，单位 deg,deg,m。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/rigid_body_6dof.py:24`

<a id="rigidbody6dofconfig-mass"></a>

#### `mass`

```python
mass: float
```

飞行器质量，单位 kg，默认 1.0。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/rigid_body_6dof.py:28`

<a id="rigidbody6dofconfig-inertia"></a>

#### `inertia`

```python
inertia: list[list[float]]
```

惯量矩阵，单位 kg*m^2，默认 3x3 单位阵。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/rigid_body_6dof.py:30`

<a id="rigidbody6dofconfig-inertia_inv"></a>

#### `inertia_inv`

```python
inertia_inv: list[list[float]]
```

惯量矩阵的逆，默认 3x3 单位阵。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/rigid_body_6dof.py:35`

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/rigid_body_6dof.py:14`

<a id="rigidbody6dofquaternion"></a>

### `RigidBody6DOFQuaternion`

```python
def RigidBody6DOFQuaternion(cfg: RigidBody6DOFConfig = _DEFAULT_CONFIG)
```

构造以四元数存储姿态的六自由度刚体 Block。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>RigidBody6DOFConfig</code> | <code>_DEFAULT_CONFIG</code> | 刚体配置，给出质量、惯量来源、大地坐标输出与参考点。 |

> [!NOTE]
>
> 输入为机体系力 `force_body` 与力矩 `moment_body`。状态为 `pos_ned`、`vel_body`、SO(3) 四元数 `quat` 与 `omega_body`。输出含 `pos_ned_out`、`vel_body_out`、`quat_out` 与 `omega_body_out`，以及 `velocity_ned`、`euler_angles`、`DCM`、 `gamma`、`chi`、`acceleration_body` 与 `angular_acceleration_body`；启用大地输出时另有 `pos_lla`。 `cfg.enable_external_mass` 为 `True` 时质量与惯量来自输入，否则来自参数。

```python
@fr.system
def Sys():
    force = fr.input("force", (3,))
    moment = fr.input("moment", (3,))
    cfg = RigidBody6DOFConfig(enable_geodetic_output=False)
    body = RigidBody6DOFQuaternion(cfg, name="body")
    force >> body.force_body
    moment >> body.moment_body
    fr.export(dcm=body.DCM)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/rigid_body_6dof.py:45`

<a id="rigidbody6dofmatrix"></a>

### `RigidBody6DOFMatrix`

```python
def RigidBody6DOFMatrix(cfg: RigidBody6DOFConfig = _DEFAULT_CONFIG)
```

构造以旋转矩阵存储姿态的六自由度刚体 Block。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>RigidBody6DOFConfig</code> | <code>_DEFAULT_CONFIG</code> | 刚体配置，给出质量、惯量来源、大地坐标输出与参考点。 |

> [!NOTE]
>
> 动力学方程与 `RigidBody6DOFQuaternion` 相同，但姿态状态是 3x3 的 SO(3) 旋转矩阵 `rotation_matrix`，对应输出 `rotation_matrix_out`。输入、其余状态与输出端口一致。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/physics/rigid_body_6dof.py:224`
