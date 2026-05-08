# rotation

## Purpose

提供 FlyRuler 标准姿态表示所需的四元数与姿态变换原语。

## Available Functions

| 对象/函数 | 用途 |
| --- | --- |
| `RotationType` | 姿态表示枚举 |
| `Quaternion.identity()` | 单位四元数 |
| `Quaternion.normalize()` | 归一化 |
| `Quaternion.conjugate()` | 共轭 |
| `Quaternion.multiply()` | 四元数乘法 |
| `Quaternion.derivative()` | 角速度驱动的四元数导数 |
| `Quaternion.rotate_vector()` | 用四元数旋转向量 |
| `Quaternion.from_euler()` | Euler 到四元数 |
| `Quaternion.to_euler()` | 四元数到 Euler |
| `Quaternion.to_dcm()` | 四元数到 DCM |

## Function Reference

### `RotationType`

包含：

- `QUATERNION`
- `DCM`
- `EULER`

### `Quaternion.identity(backend)`

返回单位四元数 `[1, 0, 0, 0]`。

### `Quaternion.normalize(backend, q)`

返回 `q / ||q||`。

### `Quaternion.conjugate(backend, q)`

返回 `[q0, -q1, -q2, -q3]`。

### `Quaternion.multiply(backend, q1, q2)`

执行标准四元数乘法。

### `Quaternion.derivative(backend, q, omega)`

实现：

```text
q_dot = 0.5 * q * [0, p, q, r]
```

### `Quaternion.rotate_vector(backend, q_ab, v_a)`

将向量从 A 系旋转到 B 系。源码采用 Rodrigues 形式的等价实现。

### `Quaternion.from_euler(backend, rpy)`

按 `Z-Y-X` 约定从 `[roll, pitch, yaw]` 构造四元数。

### `Quaternion.to_euler(backend, q)`

输出 `[roll, pitch, yaw]`。

### `Quaternion.to_dcm(backend, q)`

输出 `3x3` 方向余弦矩阵。

## Frames / Units / Conventions

- 四元数约定为标量在前。
- Euler 顺序为 `roll, pitch, yaw`。
- `to_dcm()` 的语义是若 `q_ab` 表示 A 到 B 的旋转，则 `DCM @ v_a = v_b`。

## Usage Examples

```python
quat = Quaternion.from_euler(backend, rpy)
euler = Quaternion.to_euler(backend, quat)
dcm = Quaternion.to_dcm(backend, quat)
```

## Related Blocks

- [RigidBody6DOF](/std/blocks/rigid-body-6dof)
- [DrydenTurbulence](/std/blocks/dryden-turbulence)
