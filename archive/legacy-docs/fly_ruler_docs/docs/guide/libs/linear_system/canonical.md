# canonical

传递函数与状态空间之间的规范型转换。

## 函数列表

### `controllable_canonical_form(num, den) -> (A, B, C, D)`

传递函数转为可控规范型：

$$H(s) = \frac{b_0 s^n + b_1 s^{n-1} + \cdots + b_n}{s^n + a_1 s^{n-1} + \cdots + a_n}$$

参数：

| 参数  | 类型          | 说明                                              |
| ----- | ------------- | ------------------------------------------------- |
| `num` | `list[float]` | 分子系数 $[b_0, b_1, \dots, b_n]$                 |
| `den` | `list[float]` | 分母系数 $[1, a_1, \dots, a_n]$（首项必须为 $1$） |

返回可控规范型矩阵：

$$ A = \begin{bmatrix} -a_1 & -a_2 & \cdots & -a_n \ 1 & 0 & \cdots & 0 \ \vdots & \ddots & \ddots & \vdots \ 0 & \cdots & 1 & 0 \end{bmatrix},\quad
B = \begin{bmatrix} 1 \\ 0 \\ \vdots \\ 0 \end{bmatrix}$$

$$C = \begin{bmatrix} b_n - b_0 a_n & \cdots & b_1 - b_0 a_1 \end{bmatrix},\quad
D = \begin{bmatrix} b_0 \end{bmatrix}$$

### `observable_canonical_form(num, den) -> (A, B, C, D)`

传递函数转为可观规范型。参数同 `controllable_canonical_form`。

### `tf2ss(num, den) -> (A, B, C, D)`

`controllable_canonical_form` 的别名，传递函数 → 状态空间。

### `ss2tf(A, B, C, D) -> (num, den)`

状态空间 → 传递函数系数。

## 示例

```python
from fly_ruler_std.libs.linear_system import (
    controllable_canonical_form,
    tf2ss,
    ss2tf,
)

A, B, C, D = controllable_canonical_form(num=[0, 2, 1], den=[1, 3, 2])
# H(s) = (2s + 1) / (s^2 + 3s + 2)

num, den = ss2tf(A, B, C, D)
# 逆向得到多项式系数
```

## 相关页面

- [TransferFunction](/guide/blocks/continuous-systems/transfer-function)
- [ZeroPole](/guide/blocks/continuous-systems/zero-pole)
$$
