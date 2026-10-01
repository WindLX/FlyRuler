# fly_ruler_std.libs.linear_system.transform

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

线性系统变换模块。

提供相似变换与平衡实现等状态空间变换工具，对标 MATLAB: ss2ss, balreal, canon。

## 公开成员

| 名称                                            | 类型 | 定义位置 |
| ----------------------------------------------- | ---- | -------- |
| [`similarity_transform`](#similarity_transform) | 函数 | 本页     |
| [`balreal`](#balreal)                           | 函数 | 本页     |

## 定义

<a id="similarity_transform"></a>

### `similarity_transform`

```python
def similarity_transform(A: np.ndarray, B: np.ndarray, C: np.ndarray, D: np.ndarray | None, T: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray | None]
```

对状态空间做相似变换 `x = T * z`。

变换关系为 `A_tilde = T^(-1)*A*T`、`B_tilde = T^(-1)*B`、 `C_tilde = C*T`、`D_tilde = D`。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>A</code> | <code>np.ndarray</code> | <code>—</code> | 状态矩阵 (n × n)。 |
| <code>B</code> | <code>np.ndarray</code> | <code>—</code> | 输入矩阵 (n × m)。 |
| <code>C</code> | <code>np.ndarray</code> | <code>—</code> | 输出矩阵 (p × n)。 |
| <code>D</code> | <code>np.ndarray \| None</code> | <code>—</code> | 直馈矩阵 (p × m)；为 <code>None</code> 时表示系统没有直馈项。 |
| <code>T</code> | <code>np.ndarray</code> | <code>—</code> | 非奇异变换矩阵 (n × n)。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>(A_tilde, B_tilde, C_tilde, D_tilde)</code> | 变换后的状态空间矩阵； |
| <code>np.ndarray</code> | <code>D_tilde</code> 在 <code>D</code> 为 <code>None</code> 时同样为 <code>None</code>。 |

```python
import numpy as np
from fly_ruler_std.libs.linear_system import similarity_transform

A = np.array([[0.0, 1.0], [-2.0, -3.0]])
B = np.array([[0.0], [1.0]])
C = np.array([[1.0, 0.0]])
D = np.array([[0.0]])
similarity_transform(A, B, C, D, np.eye(2))
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/linear_system/transform.py:14`

<a id="balreal"></a>

### `balreal`

```python
def balreal(A: np.ndarray, B: np.ndarray, C: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]
```

计算平衡实现 (Balanced Realization)。

求变换矩阵 `T` 使可控 Gramian 与可观 Gramian 相等且对角： `Wc = Wo = diag(hsv)`。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>A</code> | <code>np.ndarray</code> | <code>—</code> | 状态矩阵 (n × n)。 |
| <code>B</code> | <code>np.ndarray</code> | <code>—</code> | 输入矩阵 (n × m)。 |
| <code>C</code> | <code>np.ndarray</code> | <code>—</code> | 输出矩阵 (p × n)。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>(A_bal, B_bal, C_bal, T, hsv)</code> | 平衡实现矩阵、变换矩阵 <code>T</code> (n × n) |
| <code>np.ndarray</code> | 与 Hankel 奇异值 <code>hsv</code> (n,)。 |

```python
import numpy as np
from fly_ruler_std.libs.linear_system import balreal

A = np.array([[0.0, 1.0], [-2.0, -3.0]])
B = np.array([[0.0], [1.0]])
C = np.array([[1.0, 0.0]])
A_bal, B_bal, C_bal, T, hsv = balreal(A, B, C)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/linear_system/transform.py:61`
