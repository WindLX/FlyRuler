# fly_ruler_std.libs.linear_system.design

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

线性系统设计模块。

提供 LQR、Lyapunov 方程、极点配置与连续/离散转换等控制器设计工具，对标 MATLAB: lqr, care, lyap, place, acker, c2d, d2c。

## 公开成员

| 名称                                                      | 类型 | 定义位置 |
| --------------------------------------------------------- | ---- | -------- |
| [`solve_continuous_are`](#solve_continuous_are)           | 函数 | 本页     |
| [`lqr`](#lqr)                                             | 函数 | 本页     |
| [`solve_continuous_lyapunov`](#solve_continuous_lyapunov) | 函数 | 本页     |
| [`solve_discrete_lyapunov`](#solve_discrete_lyapunov)     | 函数 | 本页     |
| [`acker`](#acker)                                         | 函数 | 本页     |
| [`place`](#place)                                         | 函数 | 本页     |
| [`c2d`](#c2d)                                             | 函数 | 本页     |
| [`d2c`](#d2c)                                             | 函数 | 本页     |

## 定义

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
