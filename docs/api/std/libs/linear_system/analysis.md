# fly_ruler_std.libs.linear_system.analysis

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

线性系统分析模块。

提供可控性、可观性、稳定性分析与极点/零点计算工具，对标 MATLAB: ctrb, obsv, eig, tzero, dcgain, gram, isstable。

## 公开成员

| 名称                                                  | 类型 | 定义位置 |
| ----------------------------------------------------- | ---- | -------- |
| [`controllability_matrix`](#controllability_matrix)   | 函数 | 本页     |
| [`observability_matrix`](#observability_matrix)       | 函数 | 本页     |
| [`is_controllable`](#is_controllable)                 | 函数 | 本页     |
| [`is_observable`](#is_observable)                     | 函数 | 本页     |
| [`is_stabilizable`](#is_stabilizable)                 | 函数 | 本页     |
| [`is_detectable`](#is_detectable)                     | 函数 | 本页     |
| [`poles`](#poles)                                     | 函数 | 本页     |
| [`dc_gain`](#dc_gain)                                 | 函数 | 本页     |
| [`is_stable`](#is_stable)                             | 函数 | 本页     |
| [`stability_margins`](#stability_margins)             | 函数 | 本页     |
| [`zeros`](#zeros)                                     | 函数 | 本页     |
| [`gramian_controllability`](#gramian_controllability) | 函数 | 本页     |
| [`gramian_observability`](#gramian_observability)     | 函数 | 本页     |

## 定义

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
