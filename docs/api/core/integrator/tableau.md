# fly_ruler_core.integrator.tableau

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

显式 Runge-Kutta 方法的 Butcher 表。

每个表在构造时预计算稀疏权重映射，使 RK 迭代循环里没有 `if a_ij != 0.0` 分支：每个级只需迭代自己的非零前驱。

## 公开成员

| 名称                                | 类型 | 定义位置 |
| ----------------------------------- | ---- | -------- |
| [`ButcherTableau`](#butchertableau) | 类   | 本页     |
| [`get_tableau`](#get_tableau)       | 函数 | 本页     |

## 定义

<a id="butchertableau"></a>

### `ButcherTableau`

```python
class ButcherTableau(name: str, order: int, c: tuple[float, ...], a: tuple[tuple[float, ...], ...], b: tuple[float, ...])
```

以 Butcher 表描述的显式 Runge-Kutta 方法。

一个 s 级显式 RK 方法由下式定义：

    k_i = f( t_n + c_i·h,  y_n + h·Σ_{j=1}^{i-1} a_{ij}·k_j )
    y_{n+1} = y_n + h·Σ_{i=1}^{s} b_i·k_i

其中 a_{ij} 构成严格下三角矩阵，显式方法无需迭代求解。Butcher 表排列如下：

    c_1 | a_11  a_12  ...  a_1s
    c_2 | a_21  a_22  ...  a_2s
    ... |  ...
    c_s | a_s1  a_s2  ...  a_ss
        | b_1   b_2   ...  b_s

由于 a 矩阵中常含大量零元素，本类在构造时自动生成稀疏版本 `active_weights` 与 `active_b`，用于无分支的步进计算。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>name</code> | <code>str</code> | <code>—</code> | 方法名，例如 "RK4"。 |
| <code>order</code> | <code>int</code> | <code>—</code> | 全局精度阶数。 |
| <code>c</code> | <code>tuple[float, ...]</code> | <code>—</code> | 各级时间点，长度为 s。 |
| <code>a</code> | <code>tuple[tuple[float, ...], ...]</code> | <code>—</code> | 下三角系数矩阵，a[i][j] 是级 i 对前级 j 的权重。 |
| <code>b</code> | <code>tuple[float, ...]</code> | <code>—</code> | 输出权重，长度为 s。 |

<a id="butchertableau-name"></a>

#### `name`

```python
name: str
```

方法名。

实现位置：`packages/fly_ruler/python/fly_ruler_core/integrator/tableau.py:46`

<a id="butchertableau-order"></a>

#### `order`

```python
order: int
```

全局精度阶数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/integrator/tableau.py:48`

<a id="butchertableau-c"></a>

#### `c`

```python
c: tuple[float, ...]
```

各级时间点。

实现位置：`packages/fly_ruler/python/fly_ruler_core/integrator/tableau.py:50`

<a id="butchertableau-a"></a>

#### `a`

```python
a: tuple[tuple[float, ...], ...]
```

下三角系数矩阵。

实现位置：`packages/fly_ruler/python/fly_ruler_core/integrator/tableau.py:52`

<a id="butchertableau-b"></a>

#### `b`

```python
b: tuple[float, ...]
```

输出权重。

实现位置：`packages/fly_ruler/python/fly_ruler_core/integrator/tableau.py:54`

<a id="butchertableau-active_weights"></a>

#### `active_weights`

```python
active_weights: _ActiveWeights = field(init=False)
```

各级 `(j, a_ij)` 非零项的稀疏映射。

实现位置：`packages/fly_ruler/python/fly_ruler_core/integrator/tableau.py:57`

<a id="butchertableau-active_b"></a>

#### `active_b`

```python
active_b: _ActiveB = field(init=False)
```

输出权重 `(j, b_j)` 非零项的稀疏映射。

实现位置：`packages/fly_ruler/python/fly_ruler_core/integrator/tableau.py:59`

<a id="butchertableau-stages"></a>

#### `stages`

```python
stages: int
```

返回每步的函数求值次数。

**返回**

| 类型             | 说明   |
| ---------------- | ------ |
| <code>int</code> | 级数。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/integrator/tableau.py:79`

<a id="butchertableau-__init__"></a>

#### `__init__`

```python
def __init__(name: str, order: int, c: tuple[float, ...], a: tuple[tuple[float, ...], ...], b: tuple[float, ...]) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/integrator/tableau.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/integrator/tableau.py:17`

<a id="get_tableau"></a>

### `get_tableau`

```python
def get_tableau(method: str) -> ButcherTableau | None
```

按名称或别名查找 Butcher 表。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>method</code> | <code>str</code> | <code>—</code> | 方法名或别名，大小写不敏感。 |

**返回**

| 类型                                | 说明                                   |
| ----------------------------------- | -------------------------------------- |
| <code>ButcherTableau \| None</code> | 匹配的 Butcher 表；未找到时返回 None。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/integrator/tableau.py:344`
