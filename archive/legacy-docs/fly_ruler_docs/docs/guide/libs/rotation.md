# rotation

`fly_ruler_std.libs.rotation` 提供 scalar-first quaternion 与 body→NED rotation matrix 的 Signal 原语。函数在模型声明内使用，不接收 backend 参数；`fr.math` 和编译后端负责数值实现。

## Quaternion API

| 函数 | `Quaternion` 同名入口 | 说明 |
| --- | --- | --- |
| `normalize(q)` | `Quaternion.normalize(q)` | 对非零 quaternion 做精确单位化；零 quaternion 非法 |
| `conjugate(q)` | `Quaternion.conjugate(q)` | `[w,-x,-y,-z]` |
| `multiply(q1,q2)` | `Quaternion.multiply(q1,q2)` | Hamilton product `q1 ⊗ q2` |
| `rotate_vector(q_ab,v_a)` | `Quaternion.rotate_vector(q_ab,v_a)` | 将 A 中向量旋转到 B |
| `euler_to_quat(rpy)` | `Quaternion.from_euler(rpy)` | roll-pitch-yaw → quaternion |
| `quat_to_euler(q)` | `Quaternion.to_euler(q)` | quaternion → `[roll,pitch,yaw]` |
| `quat_to_dcm(q)` | `Quaternion.to_dcm(q)` | 与 `rotate_vector(q, v)` 等价的 3×3 DCM |
| `Quaternion.derivative(q,omega)` | — | `0.5 * q ⊗ [0,omega]` 辅助表达式 |

不存在 `RotationType` 枚举，也不存在旧文档中的 `Quaternion.*(backend, ...)` 调用形式。

## Rotation matrix API

| 函数 | `RotationMatrix` 同名入口 | 说明 |
| --- | --- | --- |
| `euler_to_matrix(rpy)` | `RotationMatrix.from_euler(rpy)` | `[roll,pitch,yaw]` → BODY→NED matrix |
| `matrix_to_euler(R)` | `RotationMatrix.to_euler(R)` | BODY→NED matrix → `[roll,pitch,yaw]` |
| `matrix_rotate_vector(R,v)` | `RotationMatrix.rotate_vector(R,v)` | 计算 `R @ v` |
| — | `RotationMatrix.identity()` | 返回 `3×3` identity Signal |

矩阵在 Python Signal 层保持 `(3,3)` shape，在扁平 `x/y` 与生成代码接口中使用 row-major 顺序。当前 API 不提供 quaternion/matrix 相互转换 helper；需要某种表示时应直接从共同的 Euler 输入构造，或在模型中显式给出所需公式。

## 方向与 Euler 角

`rotate_vector(q_ab, v_a)` 的精确定义为 `v_b = q_ab ⊗ [0,v_a] ⊗ conjugate(q_ab)`。当 `q` 是 `RigidBody6DOFQuaternion` 的 BODY→NED 姿态时：

```python
from fly_ruler_std.libs.rotation import Quaternion

velocity_ned = Quaternion.rotate_vector(quat_body_to_ned, velocity_body)
velocity_body = Quaternion.rotate_vector(
    Quaternion.conjugate(quat_body_to_ned), velocity_ned
)
```

Euler 输入/输出均为 rad，顺序 `[roll, pitch, yaw]`，公式对应 Z-Y-X（3-2-1）组合。`quat_to_dcm(q) @ v` 与 `rotate_vector(q,v)` 具有相同方向；不要把它当作 NED→BODY 矩阵。

Euler chart 在 pitch 为 ±π/2 时存在不可消除的 gimbal-lock Jacobian 奇异。仿真可以输出 Euler 供显示，但 trim、linearize、控制误差和梯度目标应直接使用 quaternion、DCM 或局部旋转向量。`Quaternion.normalize()` 不为零 quaternion 伪造 identity fallback，因为零向量没有姿态语义。

`Quaternion.derivative()` 是传统欧氏 quaternion derivative helper。标准 SO3 state 应向 `fr.dynamics()` 提供 3 维 BODY angular velocity；core 再按照 `so3_integrator` 和 state representation 完成积分，而不是把 4 维 quaternion derivative 或 9 维 matrix derivative 当作 SO3 state derivative。

```python
from fly_ruler_std.libs.rotation import RotationMatrix

rotation_matrix = RotationMatrix.from_euler(rpy)
velocity_ned = RotationMatrix.rotate_vector(rotation_matrix, velocity_body)
```

## 声明 SO3 state

Quaternion 与 rotation matrix 是同一个 `SO3` manifold 的两种 storage representation，不是两种不同流形。shape 是 representation 的唯一选择依据：

```python
import fly_ruler_core as fr

quat = fr.state("quat", (4,), manifold="SO3")
rotation_matrix = fr.state("rotation_matrix", (3, 3), manifold="SO3")

fr.dynamics(
    {
        quat: omega_body,
        rotation_matrix: omega_body,
    }
)
```

`(9,)` 不会被识别为 rotation matrix。两个 state 的 tangent size 都是 3，且都使用 body/right-trivialized 右乘语义。初始 quaternion 通常为 `[1,0,0,0]`，初始 matrix 通常为 `np.eye(3)`；特别是 matrix projected 积分要求初值合法或接近合法 SO3。

相关页面：[建模约定](/guide/conventions)、[coordinates](/guide/libs/coordinates)、[积分器与流形](/dev/std/integrator)。
