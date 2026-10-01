# fly_ruler_std.libs.rotation

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

Signal 优先的四元数与旋转矩阵工具。

所有函数构造 FlyRuler `Signal` 表达式，供 `@fr.block` 声明使用；四元数按 scalar-first 顺序存储为 `[w, x, y, z]`，欧拉角约定为弧度。

## 公开成员

| 名称                                            | 类型 | 定义位置 |
| ----------------------------------------------- | ---- | -------- |
| [`normalize`](#normalize)                       | 函数 | 本页     |
| [`conjugate`](#conjugate)                       | 函数 | 本页     |
| [`multiply`](#multiply)                         | 函数 | 本页     |
| [`rotate_vector`](#rotate_vector)               | 函数 | 本页     |
| [`euler_to_quat`](#euler_to_quat)               | 函数 | 本页     |
| [`quat_to_euler`](#quat_to_euler)               | 函数 | 本页     |
| [`quat_to_dcm`](#quat_to_dcm)                   | 函数 | 本页     |
| [`Quaternion`](#quaternion)                     | 类   | 本页     |
| [`euler_to_matrix`](#euler_to_matrix)           | 函数 | 本页     |
| [`matrix_to_euler`](#matrix_to_euler)           | 函数 | 本页     |
| [`matrix_rotate_vector`](#matrix_rotate_vector) | 函数 | 本页     |
| [`RotationMatrix`](#rotationmatrix)             | 类   | 本页     |

## 定义

<a id="normalize"></a>

### `normalize`

```python
def normalize(q: Signal) -> Signal
```

把非零四元数归一化为单位长度。

零四元数没有物理姿态，本函数不为其提供静默回退值。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>q</code> | <code>Signal</code> | <code>—</code> | 待归一化的四元数 (4, scalar-first)。 |

**返回**

| 类型                | 说明              |
| ------------------- | ----------------- |
| <code>Signal</code> | 单位四元数 (4,)。 |

```python
import fly_ruler_core as fr
from fly_ruler_std.libs.rotation import normalize

@fr.block
def Attitude():
    quat = fr.input("quat", (4,))
    fr.output("quat_unit", normalize(quat), dim=(4,))
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/rotation.py:13`

<a id="conjugate"></a>

### `conjugate`

```python
def conjugate(q: Signal) -> Signal
```

计算四元数共轭 `[w, -x, -y, -z]`。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>q</code> | <code>Signal</code> | <code>—</code> | 输入四元数 (4, scalar-first)。 |

**返回**

| 类型                | 说明                           |
| ------------------- | ------------------------------ |
| <code>Signal</code> | 共轭四元数 (4, scalar-first)。 |

```python
import fly_ruler_core as fr
from fly_ruler_std.libs.rotation import conjugate

@fr.block
def InverseRotation():
    quat = fr.input("quat", (4,))
    fr.output("quat_conj", conjugate(quat), dim=(4,))
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/rotation.py:38`

<a id="multiply"></a>

### `multiply`

```python
def multiply(q1: Signal, q2: Signal) -> Signal
```

计算 Hamilton 乘积 `q1 ⊗ q2`。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>q1</code> | <code>Signal</code> | <code>—</code> | 左乘四元数 (4, scalar-first)。 |
| <code>q2</code> | <code>Signal</code> | <code>—</code> | 右乘四元数 (4, scalar-first)。 |

**返回**

| 类型                | 说明                           |
| ------------------- | ------------------------------ |
| <code>Signal</code> | 乘积四元数 (4, scalar-first)。 |

```python
import fly_ruler_core as fr
from fly_ruler_std.libs.rotation import multiply

@fr.block
def Compose():
    q1 = fr.input("q1", (4,))
    q2 = fr.input("q2", (4,))
    fr.output("q12", multiply(q1, q2), dim=(4,))
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/rotation.py:61`

<a id="rotate_vector"></a>

### `rotate_vector`

```python
def rotate_vector(q_ab: Signal, v_a: Signal) -> Signal
```

用四元数 `q_ab` 把向量从 A 系旋转到 B 系。

等价于 `v_b = q_ab ⊗ [0, v_a] ⊗ q_ab^*`。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>q_ab</code> | <code>Signal</code> | <code>—</code> | A 系到 B 系的旋转四元数 (4, scalar-first)。 |
| <code>v_a</code> | <code>Signal</code> | <code>—</code> | A 系中的向量 (3,)。 |

**返回**

| 类型                | 说明                |
| ------------------- | ------------------- |
| <code>Signal</code> | B 系中的向量 (3,)。 |

```python
import fly_ruler_core as fr
from fly_ruler_std.libs.rotation import rotate_vector

@fr.block
def ToBody():
    q_ab = fr.input("q_ab", (4,))
    v_a = fr.input("v_a", (3,))
    fr.output("v_b", rotate_vector(q_ab, v_a), dim=(3,))
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/rotation.py:95`

<a id="euler_to_quat"></a>

### `euler_to_quat`

```python
def euler_to_quat(rpy: Signal) -> Signal
```

把 Roll-Pitch-Yaw 角 (rad) 转为四元数 (scalar-first)。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>rpy</code> | <code>Signal</code> | <code>—</code> | Roll-Pitch-Yaw 角 (3,) (rad)，顺序为 <code>[phi, theta, psi]</code>。 |

**返回**

| 类型                | 说明                           |
| ------------------- | ------------------------------ |
| <code>Signal</code> | 单位四元数 (4, scalar-first)。 |

```python
import fly_ruler_core as fr
from fly_ruler_std.libs.rotation import euler_to_quat

@fr.block
def Attitude():
    rpy = fr.input("rpy", (3,), unit="rad")
    fr.output("quat", euler_to_quat(rpy), dim=(4,))
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/rotation.py:127`

<a id="quat_to_euler"></a>

### `quat_to_euler`

```python
def quat_to_euler(q: Signal) -> Signal
```

把四元数 (scalar-first) 转为 Roll-Pitch-Yaw 角 (rad)。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>q</code> | <code>Signal</code> | <code>—</code> | 输入四元数 (4, scalar-first)。 |

**返回**

| 类型                | 说明                           |
| ------------------- | ------------------------------ |
| <code>Signal</code> | Roll-Pitch-Yaw 角 (3,) (rad)。 |

> [!NOTE]
>
> 欧拉角在俯仰 ±π/2 处存在不可消除的奇异 Jacobian；梯度类算法应直接使用四元数或 DCM。

```python
import fly_ruler_core as fr
from fly_ruler_std.libs.rotation import quat_to_euler

@fr.block
def EulerAngles():
    quat = fr.input("quat", (4,))
    fr.output("rpy", quat_to_euler(quat), dim=(3,), unit="rad")
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/rotation.py:164`

<a id="quat_to_dcm"></a>

### `quat_to_dcm`

```python
def quat_to_dcm(q: Signal) -> Signal
```

把四元数 (scalar-first) 转为方向余弦矩阵 (3×3)。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>q</code> | <code>Signal</code> | <code>—</code> | 输入四元数 (4, scalar-first)。 |

**返回**

| 类型                | 说明                  |
| ------------------- | --------------------- |
| <code>Signal</code> | 方向余弦矩阵 (3, 3)。 |

```python
import fly_ruler_core as fr
from fly_ruler_std.libs.rotation import quat_to_dcm

@fr.block
def BodyToNed():
    quat = fr.input("quat", (4,))
    fr.output("dcm", quat_to_dcm(quat), dim=(3, 3))
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/rotation.py:195`

<a id="quaternion"></a>

### `Quaternion`

```python
class Quaternion
```

四元数运算的静态方法集合，供 `@fr.block` 声明使用。

<a id="quaternion-identity"></a>

#### `identity`

```python
identity = staticmethod(lambda: fr.math.vector([1.0, 0.0, 0.0, 0.0]))
```

单位四元数 `[1, 0, 0, 0]`。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/rotation.py:228`

<a id="quaternion-normalize"></a>

#### `normalize`

```python
normalize = staticmethod(normalize)
```

把非零四元数归一化为单位长度。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/rotation.py:230`

<a id="quaternion-conjugate"></a>

#### `conjugate`

```python
conjugate = staticmethod(conjugate)
```

计算四元数共轭 `[w, -x, -y, -z]`。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/rotation.py:232`

<a id="quaternion-multiply"></a>

#### `multiply`

```python
multiply = staticmethod(multiply)
```

计算 Hamilton 乘积 `q1 ⊗ q2`。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/rotation.py:234`

<a id="quaternion-rotate_vector"></a>

#### `rotate_vector`

```python
rotate_vector = staticmethod(rotate_vector)
```

用四元数把向量从一个坐标系旋转到另一个坐标系。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/rotation.py:236`

<a id="quaternion-from_euler"></a>

#### `from_euler`

```python
from_euler = staticmethod(euler_to_quat)
```

把 Roll-Pitch-Yaw 角 (rad) 转为四元数 (scalar-first)。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/rotation.py:238`

<a id="quaternion-to_euler"></a>

#### `to_euler`

```python
to_euler = staticmethod(quat_to_euler)
```

把四元数 (scalar-first) 转为 Roll-Pitch-Yaw 角 (rad)。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/rotation.py:240`

<a id="quaternion-to_dcm"></a>

#### `to_dcm`

```python
to_dcm = staticmethod(quat_to_dcm)
```

把四元数 (scalar-first) 转为方向余弦矩阵 (3×3)。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/rotation.py:242`

<a id="quaternion-derivative"></a>

#### `derivative`

```python
def derivative(q: Signal, omega: Signal) -> Signal
```

计算四元数运动学导数 `q_dot = 0.5 * q ⊗ [0, omega]`。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>q</code> | <code>Signal</code> | <code>—</code> | 当前姿态四元数 (4, scalar-first)。 |
| <code>omega</code> | <code>Signal</code> | <code>—</code> | 机体系角速度 (3,) (rad/s)。 |

**返回**

| 类型                | 说明                           |
| ------------------- | ------------------------------ |
| <code>Signal</code> | 四元数导数 (4, scalar-first)。 |

```python
import fly_ruler_core as fr
from fly_ruler_std.libs.rotation import Quaternion

@fr.block
def Kinematics():
    quat = fr.input("quat", (4,))
    omega = fr.input("omega", (3,), unit="rad/s")
    fr.output("quat_dot", Quaternion.derivative(quat, omega), dim=(4,))
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/rotation.py:245`

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/rotation.py:225`

<a id="euler_to_matrix"></a>

### `euler_to_matrix`

```python
def euler_to_matrix(rpy: Signal) -> Signal
```

把 Roll-Pitch-Yaw 角 (rad) 转为机体系到 NED 的旋转矩阵。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>rpy</code> | <code>Signal</code> | <code>—</code> | Roll-Pitch-Yaw 角 (3,) (rad)，顺序为 <code>[phi, theta, psi]</code>。 |

**返回**

| 类型                | 说明                             |
| ------------------- | -------------------------------- |
| <code>Signal</code> | 机体系到 NED 的旋转矩阵 (3, 3)。 |

```python
import fly_ruler_core as fr
from fly_ruler_std.libs.rotation import euler_to_matrix

@fr.block
def BodyToNed():
    rpy = fr.input("rpy", (3,), unit="rad")
    fr.output("dcm", euler_to_matrix(rpy), dim=(3, 3))
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/rotation.py:273`

<a id="matrix_to_euler"></a>

### `matrix_to_euler`

```python
def matrix_to_euler(rotation_matrix: Signal) -> Signal
```

把机体系到 NED 的旋转矩阵转为 Roll-Pitch-Yaw 角 (rad)。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>rotation_matrix</code> | <code>Signal</code> | <code>—</code> | 机体系到 NED 的旋转矩阵 (3, 3)。 |

**返回**

| 类型                | 说明                           |
| ------------------- | ------------------------------ |
| <code>Signal</code> | Roll-Pitch-Yaw 角 (3,) (rad)。 |

> [!NOTE]
>
> 欧拉角在俯仰 ±π/2 处存在不可消除的奇异 Jacobian。

```python
import fly_ruler_core as fr
from fly_ruler_std.libs.rotation import matrix_to_euler

@fr.block
def EulerAngles():
    dcm = fr.input("dcm", (3, 3))
    fr.output("rpy", matrix_to_euler(dcm), dim=(3,), unit="rad")
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/rotation.py:306`

<a id="matrix_rotate_vector"></a>

### `matrix_rotate_vector`

```python
def matrix_rotate_vector(rotation_matrix: Signal, vector: Signal) -> Signal
```

用机体系到 NED 的旋转矩阵旋转向量。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>rotation_matrix</code> | <code>Signal</code> | <code>—</code> | 机体系到 NED 的旋转矩阵 (3, 3)。 |
| <code>vector</code> | <code>Signal</code> | <code>—</code> | 机体系中的向量 (3,)。 |

**返回**

| 类型                | 说明                  |
| ------------------- | --------------------- |
| <code>Signal</code> | NED 系中的向量 (3,)。 |

```python
import fly_ruler_core as fr
from fly_ruler_std.libs.rotation import matrix_rotate_vector

@fr.block
def RotateVector():
    dcm = fr.input("dcm", (3, 3))
    vec = fr.input("vec", (3,))
    fr.output("rotated", matrix_rotate_vector(dcm, vec), dim=(3,))
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/rotation.py:336`

<a id="rotationmatrix"></a>

### `RotationMatrix`

```python
class RotationMatrix
```

旋转矩阵运算的静态方法集合，供 `@fr.block` 声明使用。

<a id="rotationmatrix-identity"></a>

#### `identity`

```python
identity = staticmethod(lambda: fr.math.matrix([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]))
```

3×3 单位矩阵。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/rotation.py:364`

<a id="rotationmatrix-from_euler"></a>

#### `from_euler`

```python
from_euler = staticmethod(euler_to_matrix)
```

把 Roll-Pitch-Yaw 角 (rad) 转为机体系到 NED 的旋转矩阵。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/rotation.py:368`

<a id="rotationmatrix-to_euler"></a>

#### `to_euler`

```python
to_euler = staticmethod(matrix_to_euler)
```

把机体系到 NED 的旋转矩阵转为 Roll-Pitch-Yaw 角 (rad)。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/rotation.py:370`

<a id="rotationmatrix-rotate_vector"></a>

#### `rotate_vector`

```python
rotate_vector = staticmethod(matrix_rotate_vector)
```

用机体系到 NED 的旋转矩阵旋转向量。

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/rotation.py:372`

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/rotation.py:361`
