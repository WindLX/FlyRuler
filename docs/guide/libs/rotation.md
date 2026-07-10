# rotation

`fly_ruler_std.libs.rotation` 提供 scalar-first quaternion 的 Signal 原语。函数在模型声明内使用，不接收 backend 参数；`fr.math` 和编译后端负责数值实现。

## 公开函数与类入口

| 函数 | `Quaternion` 同名入口 | 说明 |
| --- | --- | --- |
| `normalize(q)` | `Quaternion.normalize(q)` | 返回单位 quaternion |
| `conjugate(q)` | `Quaternion.conjugate(q)` | `[w,-x,-y,-z]` |
| `multiply(q1,q2)` | `Quaternion.multiply(q1,q2)` | Hamilton product `q1 ⊗ q2` |
| `rotate_vector(q_ab,v_a)` | `Quaternion.rotate_vector(q_ab,v_a)` | 将 A 中向量旋转到 B |
| `euler_to_quat(rpy)` | `Quaternion.from_euler(rpy)` | roll-pitch-yaw → quaternion |
| `quat_to_euler(q)` | `Quaternion.to_euler(q)` | quaternion → `[roll,pitch,yaw]` |
| `quat_to_dcm(q)` | `Quaternion.to_dcm(q)` | 与 `rotate_vector(q, v)` 等价的 3×3 DCM |
| `Quaternion.derivative(q,omega)` | — | `0.5 * q ⊗ [0,omega]` 辅助表达式 |

不存在 `RotationType` 枚举，也不存在旧文档中的 `Quaternion.*(backend, ...)` 调用形式。

## 方向与 Euler 角

`rotate_vector(q_ab, v_a)` 的精确定义为 `v_b = q_ab ⊗ [0,v_a] ⊗ conjugate(q_ab)`。当 `q` 是 `RigidBody6DOF` 的 BODY→NED 姿态时：

```python
from fly_ruler_std.libs.rotation import Quaternion

velocity_ned = Quaternion.rotate_vector(quat_body_to_ned, velocity_body)
velocity_body = Quaternion.rotate_vector(
    Quaternion.conjugate(quat_body_to_ned), velocity_ned
)
```

Euler 输入/输出均为 rad，顺序 `[roll, pitch, yaw]`，公式对应 Z-Y-X（3-2-1）组合。`quat_to_dcm(q) @ v` 与 `rotate_vector(q,v)` 具有相同方向；不要把它当作 NED→BODY 矩阵。

`Quaternion.derivative()` 是传统欧氏 quaternion derivative helper。标准 SO3 状态 Block 应向 `fr.dynamics()` 提供 3 维 BODY angular velocity；core 再按照 `so3_integrator` 完成积分，而不是把这个 4 维 helper 当作 SO3 状态导数。

相关页面：[建模约定](/guide/conventions)、[coordinates](/guide/libs/coordinates)、[积分器与流形](/dev/std/integrator)。
