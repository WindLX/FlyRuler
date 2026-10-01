# fly_ruler_std.libs.linear_system.canonical

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

规范型构建模块。

提供传递函数与状态空间之间的相互转换，以及可控规范型和可观规范型的构建，对标 MATLAB: tf2ss, ss2tf, canon。

## 公开成员

| 名称 | 类型 | 定义位置 |
| --- | --- | --- |
| [`controllable_canonical_form`](#controllable_canonical_form) | 函数 | 本页 |
| [`observable_canonical_form`](#observable_canonical_form) | 函数 | 本页 |
| [`tf2ss`](#tf2ss) | 函数 | 本页 |
| [`ss2tf`](#ss2tf) | 函数 | 本页 |

## 定义

<a id="controllable_canonical_form"></a>

### `controllable_canonical_form`

```python
def controllable_canonical_form(num: list[float] | np.ndarray, den: list[float] | np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]
```

把传递函数转换为可控规范型 (Controllable Canonical Form)。

传递函数与规范型分别为:

    H(s) = (b0 s^n + b1 s^{n-1} + ... + bn) / (s^n + a1 s^{n-1} + ... + an)

    A = [[-a1, -a2, ..., -an],
         [  1,   0, ...,   0],
         ...
         [  0, ...,   1,   0]]      (n × n)
    B = [[1], [0], ..., [0]]        (n × 1)
    C = [[bn-b0*an, ..., b1-b0*a1]] (1 × n)
    D = [[b0]]                       (1 × 1)

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>num</code> | <code>list[float] \| np.ndarray</code> | <code>—</code> | 分子系数 <code>[b0, b1, ..., bn]</code>。 |
| <code>den</code> | <code>list[float] \| np.ndarray</code> | <code>—</code> | 分母系数 <code>[1, a1, ..., an]</code>，首项会被归一化为 1。 |

**返回**

| 类型                      | 说明             |
| ------------------------- | ---------------- |
| <code>(A, B, C, D)</code> | 可控规范型矩阵。 |

```python
from fly_ruler_std.libs.linear_system import controllable_canonical_form

A, B, C, D = controllable_canonical_form([1.0], [1.0, 2.0, 1.0])
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/linear_system/canonical.py:15`

<a id="observable_canonical_form"></a>

### `observable_canonical_form`

```python
def observable_canonical_form(num: list[float] | np.ndarray, den: list[float] | np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]
```

把传递函数转换为可观规范型 (Observable Canonical Form)。

可观规范型是可控规范型的对偶形式： `A_obs = A_ctrl^T`、`B_obs = C_ctrl^T`、`C_obs = B_ctrl^T`。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>num</code> | <code>list[float] \| np.ndarray</code> | <code>—</code> | 分子系数 <code>[b0, b1, ..., bn]</code>。 |
| <code>den</code> | <code>list[float] \| np.ndarray</code> | <code>—</code> | 分母系数 <code>[1, a1, ..., an]</code>。 |

**返回**

| 类型                      | 说明             |
| ------------------------- | ---------------- |
| <code>(A, B, C, D)</code> | 可观规范型矩阵。 |

```python
from fly_ruler_std.libs.linear_system import observable_canonical_form

A, B, C, D = observable_canonical_form([1.0], [1.0, 2.0, 1.0])
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/linear_system/canonical.py:91`

<a id="tf2ss"></a>

### `tf2ss`

```python
def tf2ss(num: list[float] | np.ndarray, den: list[float] | np.ndarray, form: Literal['controllable', 'observable'] = 'controllable') -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]
```

传递函数转换为状态空间的统一入口。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>num</code> | <code>list[float] \| np.ndarray</code> | <code>—</code> | 分子系数 <code>[b0, b1, ..., bn]</code>。 |
| <code>den</code> | <code>list[float] \| np.ndarray</code> | <code>—</code> | 分母系数 <code>[1, a1, ..., an]</code>。 |
| <code>form</code> | <code>Literal['controllable', 'observable']</code> | <code>'controllable'</code> | 规范型选择，<code>'controllable'</code> 或 <code>'observable'</code>，默认 <code>'controllable'</code>。 |

**返回**

| 类型                      | 说明           |
| ------------------------- | -------------- |
| <code>(A, B, C, D)</code> | 状态空间矩阵。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>ValueError</code> | <code>form</code> 不是 <code>'controllable'</code> 或 <code>'observable'</code> 时抛出。 |

```python
from fly_ruler_std.libs.linear_system import tf2ss

A, B, C, D = tf2ss([1.0], [1.0, 2.0, 1.0], form="observable")
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/linear_system/canonical.py:119`

<a id="ss2tf"></a>

### `ss2tf`

```python
def ss2tf(A: np.ndarray, B: np.ndarray, C: np.ndarray, D: np.ndarray) -> tuple[np.ndarray, np.ndarray]
```

状态空间转换为传递函数系数。

使用 Faddeev-Leverrier 算法计算 `C*(sI-A)^(-1)*B + D`。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>A</code> | <code>np.ndarray</code> | <code>—</code> | 状态矩阵 (n × n)。 |
| <code>B</code> | <code>np.ndarray</code> | <code>—</code> | 输入矩阵 (n × m)。 |
| <code>C</code> | <code>np.ndarray</code> | <code>—</code> | 输出矩阵 (p × n)。 |
| <code>D</code> | <code>np.ndarray</code> | <code>—</code> | 直馈矩阵 (p × m)。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>(num, den)</code> | <code>num</code> 形状为 (p, m, n+1)，<code>den</code> 为长度 n+1 的数组。 |

```python
import numpy as np
from fly_ruler_std.libs.linear_system import ss2tf

A = np.array([[0.0, 1.0], [-2.0, -3.0]])
B = np.array([[0.0], [1.0]])
C = np.array([[1.0, 0.0]])
D = np.array([[0.0]])
num, den = ss2tf(A, B, C, D)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/linear_system/canonical.py:154`
