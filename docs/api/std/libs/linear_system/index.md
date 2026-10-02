# fly_ruler_std.libs.linear_system

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

线性系统分析、设计与综合工具库。

对标 MATLAB Control System Toolbox 的核心功能。

## 公开成员

| 名称 | 类型 | 定义位置 |
| --- | --- | --- |
| [`controllable_canonical_form`](#controllable_canonical_form) | 函数 | 本页 |
| [`observable_canonical_form`](#observable_canonical_form) | 函数 | 本页 |
| [`tf2ss`](#tf2ss) | 函数 | 本页 |
| [`ss2tf`](#ss2tf) | 函数 | 本页 |
| [`controllability_matrix`](#controllability_matrix) | 函数 | 本页 |
| [`observability_matrix`](#observability_matrix) | 函数 | 本页 |
| [`is_controllable`](#is_controllable) | 函数 | 本页 |
| [`is_observable`](#is_observable) | 函数 | 本页 |
| [`is_stabilizable`](#is_stabilizable) | 函数 | 本页 |
| [`is_detectable`](#is_detectable) | 函数 | 本页 |
| [`is_stable`](#is_stable) | 函数 | 本页 |
| [`poles`](#poles) | 函数 | 本页 |
| [`zeros`](#zeros) | 函数 | 本页 |
| [`dc_gain`](#dc_gain) | 函数 | 本页 |
| [`stability_margins`](#stability_margins) | 函数 | 本页 |
| [`gramian_controllability`](#gramian_controllability) | 函数 | 本页 |
| [`gramian_observability`](#gramian_observability) | 函数 | 本页 |
| [`lqr`](#lqr) | 函数 | 本页 |
| [`solve_continuous_are`](#solve_continuous_are) | 函数 | 本页 |
| [`solve_continuous_lyapunov`](#solve_continuous_lyapunov) | 函数 | 本页 |
| [`solve_discrete_lyapunov`](#solve_discrete_lyapunov) | 函数 | 本页 |
| [`acker`](#acker) | 函数 | 本页 |
| [`place`](#place) | 函数 | 本页 |
| [`c2d`](#c2d) | 函数 | 本页 |
| [`d2c`](#d2c) | 函数 | 本页 |
| [`similarity_transform`](#similarity_transform) | 函数 | 本页 |
| [`balreal`](#balreal) | 函数 | 本页 |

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

<a id="controllability_matrix"></a>

### `controllability_matrix`

```python
def controllability_matrix(A: np.ndarray, B: np.ndarray) -> np.ndarray
```

构造可控性矩阵 `C = [B, AB, A^2*B, ..., A^(n-1)*B]`。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>A</code> | <code>np.ndarray</code> | <code>—</code> | 状态矩阵 (n × n)。 |
| <code>B</code> | <code>np.ndarray</code> | <code>—</code> | 输入矩阵 (n × m)。 |

**返回**

| 类型                    | 说明                   |
| ----------------------- | ---------------------- |
| <code>np.ndarray</code> | 可控性矩阵 (n × n*m)。 |

```python
import numpy as np
from fly_ruler_std.libs.linear_system import controllability_matrix

A = np.array([[0.0, 1.0], [-2.0, -3.0]])
B = np.array([[0.0], [1.0]])
controllability_matrix(A, B)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/linear_system/analysis.py:14`

<a id="observability_matrix"></a>

### `observability_matrix`

```python
def observability_matrix(A: np.ndarray, C: np.ndarray) -> np.ndarray
```

构造可观性矩阵 `O = [C; C*A; C*A^2; ...; C*A^(n-1)]`。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>A</code> | <code>np.ndarray</code> | <code>—</code> | 状态矩阵 (n × n)。 |
| <code>C</code> | <code>np.ndarray</code> | <code>—</code> | 输出矩阵 (p × n)。 |

**返回**

| 类型                    | 说明                   |
| ----------------------- | ---------------------- |
| <code>np.ndarray</code> | 可观性矩阵 (n*p × n)。 |

```python
import numpy as np
from fly_ruler_std.libs.linear_system import observability_matrix

A = np.array([[0.0, 1.0], [-2.0, -3.0]])
C = np.array([[1.0, 0.0]])
observability_matrix(A, C)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/linear_system/analysis.py:44`

<a id="is_controllable"></a>

### `is_controllable`

```python
def is_controllable(A: np.ndarray, B: np.ndarray, tol: float = 1e-09) -> bool
```

测试 (A, B) 是否可控，判据为 `rank(ctrb) == n`。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>A</code> | <code>np.ndarray</code> | <code>—</code> | 状态矩阵 (n × n)。 |
| <code>B</code> | <code>np.ndarray</code> | <code>—</code> | 输入矩阵 (n × m)。 |
| <code>tol</code> | <code>float</code> | <code>1e-09</code> | 秩判定的相对容差，默认 <code>1e-9</code>。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>bool</code> | 可控时返回 <code>True</code>，否则返回 <code>False</code>。 |

```python
import numpy as np
from fly_ruler_std.libs.linear_system import is_controllable

A = np.array([[0.0, 1.0], [-2.0, -3.0]])
B = np.array([[0.0], [1.0]])
is_controllable(A, B)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/linear_system/analysis.py:76`

<a id="is_observable"></a>

### `is_observable`

```python
def is_observable(A: np.ndarray, C: np.ndarray, tol: float = 1e-09) -> bool
```

测试 (A, C) 是否可观，判据为 `rank(obsv) == n`。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>A</code> | <code>np.ndarray</code> | <code>—</code> | 状态矩阵 (n × n)。 |
| <code>C</code> | <code>np.ndarray</code> | <code>—</code> | 输出矩阵 (p × n)。 |
| <code>tol</code> | <code>float</code> | <code>1e-09</code> | 秩判定的相对容差，默认 <code>1e-9</code>。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>bool</code> | 可观时返回 <code>True</code>，否则返回 <code>False</code>。 |

```python
import numpy as np
from fly_ruler_std.libs.linear_system import is_observable

A = np.array([[0.0, 1.0], [-2.0, -3.0]])
C = np.array([[1.0, 0.0]])
is_observable(A, C)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/linear_system/analysis.py:103`

<a id="is_stabilizable"></a>

### `is_stabilizable`

```python
def is_stabilizable(A: np.ndarray, B: np.ndarray, tol: float = 1e-09) -> bool
```

测试 (A, B) 是否可镇定。

等价于所有不可控模态的实部均小于 0，使用 PBH 秩检验。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>A</code> | <code>np.ndarray</code> | <code>—</code> | 状态矩阵 (n × n)。 |
| <code>B</code> | <code>np.ndarray</code> | <code>—</code> | 输入矩阵 (n × m)。 |
| <code>tol</code> | <code>float</code> | <code>1e-09</code> | 秩判定的容差，默认 <code>1e-9</code>。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>bool</code> | 可镇定时返回 <code>True</code>，否则返回 <code>False</code>。 |

```python
import numpy as np
from fly_ruler_std.libs.linear_system import is_stabilizable

A = np.array([[0.0, 1.0], [-2.0, -3.0]])
B = np.array([[0.0], [1.0]])
is_stabilizable(A, B)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/linear_system/analysis.py:130`

<a id="is_detectable"></a>

### `is_detectable`

```python
def is_detectable(A: np.ndarray, C: np.ndarray, tol: float = 1e-09) -> bool
```

测试 (A, C) 是否可检测。

等价于所有不可观模态的实部均小于 0，使用 PBH 秩检验。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>A</code> | <code>np.ndarray</code> | <code>—</code> | 状态矩阵 (n × n)。 |
| <code>C</code> | <code>np.ndarray</code> | <code>—</code> | 输出矩阵 (p × n)。 |
| <code>tol</code> | <code>float</code> | <code>1e-09</code> | 秩判定的容差，默认 <code>1e-9</code>。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>bool</code> | 可检测时返回 <code>True</code>，否则返回 <code>False</code>。 |

```python
import numpy as np
from fly_ruler_std.libs.linear_system import is_detectable

A = np.array([[0.0, 1.0], [-2.0, -3.0]])
C = np.array([[1.0, 0.0]])
is_detectable(A, C)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/linear_system/analysis.py:169`

<a id="is_stable"></a>

### `is_stable`

```python
def is_stable(A: np.ndarray, tol: float = 1e-09) -> bool
```

测试连续系统是否稳定，判据为所有 `Re(lambda_i) < tol`。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>A</code> | <code>np.ndarray</code> | <code>—</code> | 状态矩阵 (n × n)。 |
| <code>tol</code> | <code>float</code> | <code>1e-09</code> | 实部阈值，默认 <code>1e-9</code>。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>bool</code> | 稳定时返回 <code>True</code>，否则返回 <code>False</code>。 |

```python
import numpy as np
from fly_ruler_std.libs.linear_system import is_stable

is_stable(np.array([[0.0, 1.0], [-2.0, -3.0]]))
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/linear_system/analysis.py:262`

<a id="poles"></a>

### `poles`

```python
def poles(A: np.ndarray) -> np.ndarray
```

返回系统极点，即 `A` 的特征值。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>A</code> | <code>np.ndarray</code> | <code>—</code> | 状态矩阵 (n × n)。 |

**返回**

| 类型                    | 说明            |
| ----------------------- | --------------- |
| <code>np.ndarray</code> | 极点数组 (n,)。 |

```python
import numpy as np
from fly_ruler_std.libs.linear_system import poles

poles(np.array([[0.0, 1.0], [-2.0, -3.0]]))
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/linear_system/analysis.py:208`

<a id="zeros"></a>

### `zeros`

```python
def zeros(A: np.ndarray, B: np.ndarray, C: np.ndarray, D: np.ndarray, tol: float = 1e-09) -> np.ndarray | None
```

计算传输零点。

对 Rosenbrock 系统矩阵做广义特征值分解： `zeros = eig([A B; C D], [I 0; 0 0])`。仅适用于方阵系统 (p == m)。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>A</code> | <code>np.ndarray</code> | <code>—</code> | 状态矩阵 (n × n)。 |
| <code>B</code> | <code>np.ndarray</code> | <code>—</code> | 输入矩阵 (n × m)。 |
| <code>C</code> | <code>np.ndarray</code> | <code>—</code> | 输出矩阵 (p × n)。 |
| <code>D</code> | <code>np.ndarray</code> | <code>—</code> | 直馈矩阵 (p × m)，p 必须等于 m。 |
| <code>tol</code> | <code>float</code> | <code>1e-09</code> | 保留参数，当前实现未使用，默认 <code>1e-9</code>。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>np.ndarray \| None</code> | 有限零点数组；非方阵系统、无有限零点或分解失败时返回 <code>None</code>。 |

```python
import numpy as np
from fly_ruler_std.libs.linear_system import zeros

A = np.array([[0.0, 1.0], [-2.0, -3.0]])
B = np.array([[0.0], [1.0]])
C = np.array([[1.0, 0.0]])
D = np.array([[0.0]])
zeros(A, B, C, D)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/linear_system/analysis.py:318`

<a id="dc_gain"></a>

### `dc_gain`

```python
def dc_gain(A: np.ndarray, B: np.ndarray, C: np.ndarray, D: np.ndarray) -> np.ndarray
```

计算 DC 增益（稳态增益）`-C*A^(-1)*B + D`。

仅当 `A` 可逆时该式有定义。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>A</code> | <code>np.ndarray</code> | <code>—</code> | 状态矩阵 (n × n)，必须可逆。 |
| <code>B</code> | <code>np.ndarray</code> | <code>—</code> | 输入矩阵 (n × m)。 |
| <code>C</code> | <code>np.ndarray</code> | <code>—</code> | 输出矩阵 (p × n)。 |
| <code>D</code> | <code>np.ndarray</code> | <code>—</code> | 直馈矩阵 (p × m)。 |

**返回**

| 类型                    | 说明                  |
| ----------------------- | --------------------- |
| <code>np.ndarray</code> | DC 增益矩阵 (p × m)。 |

```python
import numpy as np
from fly_ruler_std.libs.linear_system import dc_gain

A = np.array([[0.0, 1.0], [-2.0, -3.0]])
B = np.array([[0.0], [1.0]])
C = np.array([[1.0, 0.0]])
D = np.array([[0.0]])
dc_gain(A, B, C, D)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/linear_system/analysis.py:228`

<a id="stability_margins"></a>

### `stability_margins`

```python
def stability_margins(A: np.ndarray) -> dict[str, float]
```

计算连续系统的稳定裕度信息。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>A</code> | <code>np.ndarray</code> | <code>—</code> | 状态矩阵 (n × n)。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>dict[str, float]</code> | 稳定裕度字典，键为 <code>real_min</code>（最负实部）、<code>real_max</code>（最靠近虚轴的 |
| <code>dict[str, float]</code> | 实部）、<code>damping_min</code>（最小阻尼比）与 <code>spectral_radius</code>（谱半径）。 |

```python
import numpy as np
from fly_ruler_std.libs.linear_system import stability_margins

stability_margins(np.array([[0.0, 1.0], [-2.0, -3.0]]))
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/linear_system/analysis.py:284`

<a id="gramian_controllability"></a>

### `gramian_controllability`

```python
def gramian_controllability(A: np.ndarray, B: np.ndarray) -> np.ndarray
```

求解连续时间可控性 Gramian `A*Wc + Wc*A^T + B*B^T = 0`。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>A</code> | <code>np.ndarray</code> | <code>—</code> | 状态矩阵 (n × n)。 |
| <code>B</code> | <code>np.ndarray</code> | <code>—</code> | 输入矩阵 (n × m)。 |

**返回**

| 类型                    | 说明                                   |
| ----------------------- | -------------------------------------- |
| <code>np.ndarray</code> | 可控 Gramian <code>Wc</code> (n × n)。 |

```python
import numpy as np
from fly_ruler_std.libs.linear_system import gramian_controllability

A = np.array([[0.0, 1.0], [-2.0, -3.0]])
B = np.array([[0.0], [1.0]])
gramian_controllability(A, B)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/linear_system/analysis.py:374`

<a id="gramian_observability"></a>

### `gramian_observability`

```python
def gramian_observability(A: np.ndarray, C: np.ndarray) -> np.ndarray
```

求解连续时间可观性 Gramian `A^T*Wo + Wo*A + C^T*C = 0`。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>A</code> | <code>np.ndarray</code> | <code>—</code> | 状态矩阵 (n × n)。 |
| <code>C</code> | <code>np.ndarray</code> | <code>—</code> | 输出矩阵 (p × n)。 |

**返回**

| 类型                    | 说明                                   |
| ----------------------- | -------------------------------------- |
| <code>np.ndarray</code> | 可观 Gramian <code>Wo</code> (n × n)。 |

```python
import numpy as np
from fly_ruler_std.libs.linear_system import gramian_observability

A = np.array([[0.0, 1.0], [-2.0, -3.0]])
C = np.array([[1.0, 0.0]])
gramian_observability(A, C)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/linear_system/analysis.py:401`

<a id="lqr"></a>

### `lqr`

```python
def lqr(A: np.ndarray, B: np.ndarray, Q: np.ndarray, R: np.ndarray, N: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray, np.ndarray]
```

求解连续时间 LQR (Linear Quadratic Regulator)。

求解问题:

    min ∫ (x^T Q x + u^T R u + 2 x^T N u) dt
    s.t. dx = A x + B u

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>A</code> | <code>np.ndarray</code> | <code>—</code> | 状态矩阵 (n × n)。 |
| <code>B</code> | <code>np.ndarray</code> | <code>—</code> | 输入矩阵 (n × m)。 |
| <code>Q</code> | <code>np.ndarray</code> | <code>—</code> | 状态权重 (n × n)，半正定。 |
| <code>R</code> | <code>np.ndarray</code> | <code>—</code> | 控制权重 (m × m)，正定。 |
| <code>N</code> | <code>np.ndarray \| None</code> | <code>None</code> | 交叉项 (n × m)，可选，默认 <code>None</code>。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>(K, P, E)</code> | <code>K</code> 为最优反馈增益 (m × n)，<code>P</code> 为 Riccati 方程解 |
| <code>np.ndarray</code> | (n × n)，<code>E</code> 为闭环系统特征值 (n,)。 |

```python
import numpy as np
from fly_ruler_std.libs.linear_system import lqr

A = np.array([[0.0, 1.0], [-2.0, -3.0]])
B = np.array([[0.0], [1.0]])
K, P, E = lqr(A, B, np.eye(2), np.eye(1))
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/linear_system/design.py:67`

<a id="solve_continuous_are"></a>

### `solve_continuous_are`

```python
def solve_continuous_are(A: np.ndarray, B: np.ndarray, Q: np.ndarray, R: np.ndarray, N: np.ndarray | None = None) -> np.ndarray
```

求解连续时间代数 Riccati 方程 (CARE)。

方程为 `A^T P + P A - (P B + N) R^(-1) (B^T P + N^T) + Q = 0`，内部委托 `scipy.linalg.solve_continuous_are`。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>A</code> | <code>np.ndarray</code> | <code>—</code> | 状态矩阵 (n × n)。 |
| <code>B</code> | <code>np.ndarray</code> | <code>—</code> | 输入矩阵 (n × m)。 |
| <code>Q</code> | <code>np.ndarray</code> | <code>—</code> | 状态权重 (n × n)，半正定。 |
| <code>R</code> | <code>np.ndarray</code> | <code>—</code> | 控制权重 (m × m)，正定。 |
| <code>N</code> | <code>np.ndarray \| None</code> | <code>None</code> | 交叉项 (n × m)，可选，默认 <code>None</code>。 |

**返回**

| 类型                    | 说明                                             |
| ----------------------- | ------------------------------------------------ |
| <code>np.ndarray</code> | <code>P</code>: Riccati 方程解 (n × n)，半正定。 |

```python
import numpy as np
from fly_ruler_std.libs.linear_system import solve_continuous_are

A = np.array([[0.0, 1.0], [-2.0, -3.0]])
B = np.array([[0.0], [1.0]])
Q = np.eye(2)
R = np.eye(1)
solve_continuous_are(A, B, Q, R)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/linear_system/design.py:18`

<a id="solve_continuous_lyapunov"></a>

### `solve_continuous_lyapunov`

```python
def solve_continuous_lyapunov(A: np.ndarray, Q: np.ndarray) -> np.ndarray
```

求解连续时间 Lyapunov 方程 `A P + P A^T + Q = 0`。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>A</code> | <code>np.ndarray</code> | <code>—</code> | 系统矩阵 (n × n)。 |
| <code>Q</code> | <code>np.ndarray</code> | <code>—</code> | 方阵 (n × n)。 |

**返回**

| 类型                    | 说明                                  |
| ----------------------- | ------------------------------------- |
| <code>np.ndarray</code> | <code>P</code>: Lyapunov 解 (n × n)。 |

```python
import numpy as np
from fly_ruler_std.libs.linear_system import solve_continuous_lyapunov

A = np.array([[0.0, 1.0], [-2.0, -3.0]])
solve_continuous_lyapunov(A, -np.eye(2))
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/linear_system/design.py:117`

<a id="solve_discrete_lyapunov"></a>

### `solve_discrete_lyapunov`

```python
def solve_discrete_lyapunov(A: np.ndarray, Q: np.ndarray) -> np.ndarray
```

求解离散时间 Lyapunov 方程 `A P A^T - P + Q = 0`。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>A</code> | <code>np.ndarray</code> | <code>—</code> | 系统矩阵 (n × n)。 |
| <code>Q</code> | <code>np.ndarray</code> | <code>—</code> | 方阵 (n × n)。 |

**返回**

| 类型                    | 说明                                  |
| ----------------------- | ------------------------------------- |
| <code>np.ndarray</code> | <code>P</code>: Lyapunov 解 (n × n)。 |

```python
import numpy as np
from fly_ruler_std.libs.linear_system import solve_discrete_lyapunov

A = np.array([[0.9, 0.0], [0.0, 0.8]])
solve_discrete_lyapunov(A, np.eye(2))
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/linear_system/design.py:143`

<a id="acker"></a>

### `acker`

```python
def acker(A: np.ndarray, B: np.ndarray, p: list[float] | np.ndarray) -> np.ndarray
```

使用 Ackermann 公式配置极点。

仅适用于 SISO 系统（`B` 为列向量），按下式计算：

    K = [0 ... 0 1] * C^{-1} * polyval(A, p)

其中 `C` 为可控性矩阵。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>A</code> | <code>np.ndarray</code> | <code>—</code> | 状态矩阵 (n × n)。 |
| <code>B</code> | <code>np.ndarray</code> | <code>—</code> | 输入矩阵 (n × 1)。 |
| <code>p</code> | <code>list[float] \| np.ndarray</code> | <code>—</code> | 期望闭环极点，长度必须为 n。 |

**返回**

| 类型                    | 说明                               |
| ----------------------- | ---------------------------------- |
| <code>np.ndarray</code> | <code>K</code>: 反馈增益 (1 × n)。 |

**异常**

| 类型                    | 说明                                              |
| ----------------------- | ------------------------------------------------- |
| <code>ValueError</code> | <code>B</code> 不是列向量（非 SISO 系统）时抛出。 |

```python
import numpy as np
from fly_ruler_std.libs.linear_system import acker

A = np.array([[0.0, 1.0], [-2.0, -3.0]])
B = np.array([[0.0], [1.0]])
acker(A, B, [-1.0, -2.0])
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/linear_system/design.py:175`

<a id="place"></a>

### `place`

```python
def place(A: np.ndarray, B: np.ndarray, p: list[float] | np.ndarray) -> np.ndarray
```

使用鲁棒算法配置多变量系统极点。

采用 Kautsky-Nichols-Van Dooren 算法，支持 MIMO，内部委托 `scipy.signal.place_poles`。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>A</code> | <code>np.ndarray</code> | <code>—</code> | 状态矩阵 (n × n)。 |
| <code>B</code> | <code>np.ndarray</code> | <code>—</code> | 输入矩阵 (n × m)。 |
| <code>p</code> | <code>list[float] \| np.ndarray</code> | <code>—</code> | 期望闭环极点，长度为 n。 |

**返回**

| 类型                    | 说明                               |
| ----------------------- | ---------------------------------- |
| <code>np.ndarray</code> | <code>K</code>: 反馈增益 (m × n)。 |

```python
import numpy as np
from fly_ruler_std.libs.linear_system import place

A = np.array([[0.0, 1.0], [-2.0, -3.0]])
B = np.array([[0.0], [1.0]])
place(A, B, [-1.0, -2.0])
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/linear_system/design.py:245`

<a id="c2d"></a>

### `c2d`

```python
def c2d(A: np.ndarray, B: np.ndarray, C: np.ndarray, D: np.ndarray, dt: float, method: str = 'zoh') -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]
```

把连续系统转换为离散系统（默认零阶保持器）。

连续系统 `dx = A x + B u, y = C x + D u` 以步长 `dt` 采样后得到 `x[k+1] = Ad x[k] + Bd u[k], y[k] = Cd x[k] + Dd u[k]`。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>A</code> | <code>np.ndarray</code> | <code>—</code> | 连续状态矩阵 (n × n)。 |
| <code>B</code> | <code>np.ndarray</code> | <code>—</code> | 连续输入矩阵 (n × m)。 |
| <code>C</code> | <code>np.ndarray</code> | <code>—</code> | 连续输出矩阵 (p × n)。 |
| <code>D</code> | <code>np.ndarray</code> | <code>—</code> | 连续直馈矩阵 (p × m)。 |
| <code>dt</code> | <code>float</code> | <code>—</code> | 采样周期 (s)。 |
| <code>method</code> | <code>str</code> | <code>'zoh'</code> | 离散化方法，目前仅支持 <code>'zoh'</code> (零阶保持器，默认)。 |

**返回**

| 类型                          | 说明           |
| ----------------------------- | -------------- |
| <code>(Ad, Bd, Cd, Dd)</code> | 离散系统矩阵。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>ValueError</code> | <code>method</code> 不是 <code>'zoh'</code> 时抛出。 |

```python
import numpy as np
from fly_ruler_std.libs.linear_system import c2d

A = np.array([[0.0, 1.0], [-2.0, -3.0]])
B = np.array([[0.0], [1.0]])
C = np.array([[1.0, 0.0]])
D = np.array([[0.0]])
Ad, Bd, Cd, Dd = c2d(A, B, C, D, 0.01)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/linear_system/design.py:285`

<a id="d2c"></a>

### `d2c`

```python
def d2c(A: np.ndarray, B: np.ndarray, C: np.ndarray, D: np.ndarray, dt: float) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]
```

把离散系统转换为连续系统。

以对数矩阵法从 `x[k+1] = Ad x[k] + Bd u[k]` 反推 `dx = A x + B u`，其中 `A = (1/dt) * logm(Ad)`。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>A</code> | <code>np.ndarray</code> | <code>—</code> | 离散状态矩阵 (n × n)。 |
| <code>B</code> | <code>np.ndarray</code> | <code>—</code> | 离散输入矩阵 (n × m)。 |
| <code>C</code> | <code>np.ndarray</code> | <code>—</code> | 离散输出矩阵 (p × n)。 |
| <code>D</code> | <code>np.ndarray</code> | <code>—</code> | 离散直馈矩阵 (p × m)。 |
| <code>dt</code> | <code>float</code> | <code>—</code> | 采样周期 (s)。 |

**返回**

| 类型                          | 说明           |
| ----------------------------- | -------------- |
| <code>(Ac, Bc, Cc, Dc)</code> | 连续系统矩阵。 |

```python
import numpy as np
from fly_ruler_std.libs.linear_system import d2c

A = np.array([[0.9, 0.0], [0.0, 0.8]])
B = np.array([[1.0], [1.0]])
C = np.array([[1.0, 0.0]])
D = np.array([[0.0]])
Ac, Bc, Cc, Dc = d2c(A, B, C, D, 0.01)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/libs/linear_system/design.py:347`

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
