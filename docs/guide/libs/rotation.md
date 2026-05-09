# rotation

四元数与姿态变换原语。采用标量在前约定 `[q0, q1, q2, q3]`。

## 可用函数

| 函数                                           | 说明                                        |
| ---------------------------------------------- | ------------------------------------------- |
| `Quaternion.identity(backend)`                 | 单位四元数 $[1, 0, 0, 0]$                   |
| `Quaternion.normalize(backend, q)`             | 归一化 $q / \lVert q \rVert$                |
| `Quaternion.conjugate(backend, q)`             | 共轭 $[q0, -q1, -q2, -q3]$                  |
| `Quaternion.multiply(backend, q1, q2)`         | 四元数乘法                                  |
| `Quaternion.derivative(backend, q, omega)`     | $\dot{q} = 0.5 \cdot q \otimes [0, \omega]$ |
| `Quaternion.rotate_vector(backend, q_ab, v_a)` | 用四元数旋转向量 (A→B)                      |
| `Quaternion.from_euler(backend, rpy)`          | Euler → 四元数 (Z-Y-X)                      |
| `Quaternion.to_euler(backend, q)`              | 四元数 → Euler `[roll, pitch, yaw]`         |
| `Quaternion.to_dcm(backend, q)`                | 四元数 → 3×3 DCM                            |

## `RotationType`

枚举值：`QUATERNION`、`DCM`、`EULER`

## 约定

- 四元数：**标量在前**
- Euler 顺序：`[roll, pitch, yaw]`，旋转序列 Z-Y-X
- `to_dcm()` 语义：若 `q_ab` 表示 A→B，则 `DCM @ v_a = v_b`
- `rotate_vector` 内部使用 Rodrigues 形式的等价实现

## 示例

```python
from fly_ruler_std.libs.rotation import Quaternion

q = Quaternion.from_euler(backend, [0.1, 0.2, 0.3])  # roll=0.1, pitch=0.2, yaw=0.3
euler = Quaternion.to_euler(backend, q)
dcm = Quaternion.to_dcm(backend, q)
```

## 相关页面

- [coordinates](/guide/libs/coordinates)
- [RigidBody6DOF](/guide/blocks/physics/rigid-body-6dof)
- [Modeling Conventions](/guide/conventions)
