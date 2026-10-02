# fly_ruler_std.blocks.continous

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

连续时间 Block。

## 公开成员

| 名称                                                  | 类型 | 定义位置 |
| ----------------------------------------------------- | ---- | -------- |
| [`BoundedIntegrator`](#boundedintegrator)             | 函数 | 本页     |
| [`BoundedIntegratorConfig`](#boundedintegratorconfig) | 类   | 本页     |
| [`Derivative`](#derivative)                           | 函数 | 本页     |
| [`DerivativeConfig`](#derivativeconfig)               | 类   | 本页     |
| [`StateSpace`](#statespace)                           | 函数 | 本页     |
| [`StateSpaceConfig`](#statespaceconfig)               | 类   | 本页     |
| [`TransferFunction`](#transferfunction)               | 函数 | 本页     |
| [`TransferFunctionConfig`](#transferfunctionconfig)   | 类   | 本页     |
| [`ZeroPole`](#zeropole)                               | 函数 | 本页     |
| [`ZeroPoleConfig`](#zeropoleconfig)                   | 类   | 本页     |

## 定义

<a id="boundedintegrator"></a>

### `BoundedIntegrator`

```python
def BoundedIntegrator(cfg: BoundedIntegratorConfig = _DEFAULT_CONFIG)
```

构造带状态上下限约束的有界积分器 Block。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>BoundedIntegratorConfig</code> | <code>_DEFAULT_CONFIG</code> | 积分器配置，<code>xdim</code> 为状态向量维数。 |

> [!NOTE]
>
> 输入 `xdot` 为状态导数，状态 `x` 经 `fr.dynamics` 积分，输出 `x_out` 为状态值。参数 `upper_limit` 与 `lower_limit` 为状态上下限，默认分别为正、负无穷大；约束在积分后把 `x` 裁剪到区间内。

```python
@fr.system
def Sys():
    xdot = fr.input("xdot", (1,))
    cfg = BoundedIntegratorConfig(xdim=1)
    integrator = BoundedIntegrator(cfg, name="integrator")
    xdot >> integrator.xdot
    fr.export(x=integrator.x_out)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/integrator.py:27`

<a id="boundedintegratorconfig"></a>

### `BoundedIntegratorConfig`

```python
class BoundedIntegratorConfig(BaseModel)
```

有界积分器的编译期配置。

<a id="boundedintegratorconfig-xdim"></a>

#### `xdim`

```python
xdim: int = 1
```

状态向量维数，必须为正整数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/integrator.py:20`

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/integrator.py:17`

<a id="derivative"></a>

### `Derivative`

```python
def Derivative(cfg: DerivativeConfig = _DEFAULT_CONFIG)
```

构造带一阶低通滤波的数值微分 Block。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>DerivativeConfig</code> | <code>_DEFAULT_CONFIG</code> | 微分配置，<code>xdim</code> 为信号维数，<code>tau</code> 为滤波时间常数。 |

> [!NOTE]
>
> 传递函数为 `G(s) = s / (tau * s + 1)`。输入 `u` 为待微分信号，状态 `x` 为滤波器内部状态，输出 `dy` 为滤波后的微分值，参数 `tau` 为时间常数。

```python
@fr.system
def Sys():
    u = fr.input("u", (1,))
    derivative = Derivative(DerivativeConfig(xdim=1), name="derivative")
    u >> derivative.u
    fr.export(dy=derivative.dy)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/derivative.py:26`

<a id="derivativeconfig"></a>

### `DerivativeConfig`

```python
class DerivativeConfig(BaseModel)
```

数值微分的编译期配置。

<a id="derivativeconfig-xdim"></a>

#### `xdim`

```python
xdim: int = 1
```

信号维数，必须为正整数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/derivative.py:15`

<a id="derivativeconfig-tau"></a>

#### `tau`

```python
tau: float = 1e-05
```

滤波时间常数，必须为正数，越小微分越精确。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/derivative.py:17`

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/derivative.py:12`

<a id="statespace"></a>

### `StateSpace`

```python
def StateSpace(cfg: StateSpaceConfig = _DEFAULT_STATE_SPACE_CONFIG)
```

构造线性连续状态空间 Block。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>StateSpaceConfig</code> | <code>_DEFAULT_STATE_SPACE_CONFIG</code> | 状态空间配置，给出状态、输入与输出维数。 |

> [!NOTE]
>
> 方程为 `dx = A @ x + B @ u` 与 `y = C @ x + D @ u`。输入 `u` 为控制量，状态 `x` 为系统状态，输出 `y` 为系统输出。参数 `A`、 `B`、`C`、`D` 默认分别为零矩阵、零矩阵、矩形单位阵与零矩阵。

```python
@fr.system
def Sys():
    u = fr.input("u", (1,))
    plant = StateSpace(StateSpaceConfig(xdim=2, udim=1, ydim=1), name="plant")
    u >> plant.u
    fr.export(y=plant.y)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/state_space.py:31`

<a id="statespaceconfig"></a>

### `StateSpaceConfig`

```python
class StateSpaceConfig(BaseModel)
```

线性状态空间模型的编译期配置。

<a id="statespaceconfig-xdim"></a>

#### `xdim`

```python
xdim: int = 1
```

状态向量维数，必须为正整数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/state_space.py:20`

<a id="statespaceconfig-udim"></a>

#### `udim`

```python
udim: int = 1
```

输入向量维数，必须为正整数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/state_space.py:22`

<a id="statespaceconfig-ydim"></a>

#### `ydim`

```python
ydim: int = 1
```

输出向量维数，必须为正整数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/state_space.py:24`

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/state_space.py:17`

<a id="transferfunction"></a>

### `TransferFunction`

```python
def TransferFunction(cfg: TransferFunctionConfig = _DEFAULT_CONFIG)
```

按可控规范型构造 SISO 传递函数 Block。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>TransferFunctionConfig</code> | <code>_DEFAULT_CONFIG</code> | 传递函数配置，<code>num</code> 与 <code>den</code> 为分子、分母系数。 |

> [!NOTE]
>
> `H(s) = num(s) / den(s)`，经 `controllable_canonical_form` 转成状态空间实现。输入 `u` 与输出 `y` 为标量，状态 `x` 维数为 `len(den) - 1`，参数 `A`、`B`、`C`、`D` 为实现矩阵。

```python
@fr.system
def Sys():
    u = fr.input("u", (1,))
    cfg = TransferFunctionConfig(num=[0.0, 1.0], den=[1.0, 1.0])
    transfer = TransferFunction(cfg, name="transfer")
    u >> transfer.u
    fr.export(y=transfer.y)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/transfer_funtion.py:30`

<a id="transferfunctionconfig"></a>

### `TransferFunctionConfig`

```python
class TransferFunctionConfig(BaseModel)
```

SISO 传递函数的编译期配置。

<a id="transferfunctionconfig-num"></a>

#### `num`

```python
num: list[float] = ...
```

分子系数 `[b0, b1, ..., bn]`，至少一个元素，首项对应最高次。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/transfer_funtion.py:17`

<a id="transferfunctionconfig-den"></a>

#### `den`

```python
den: list[float] = ...
```

分母系数 `[1, a1, ..., an]`，至少两个元素，首项约定为 1。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/transfer_funtion.py:21`

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/transfer_funtion.py:14`

<a id="zeropole"></a>

### `ZeroPole`

```python
def ZeroPole(cfg: ZeroPoleConfig = _DEFAULT_CONFIG)
```

展开零极点形式后构造传递函数 Block。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>ZeroPoleConfig</code> | <code>_DEFAULT_CONFIG</code> | 零极点配置，<code>zeros</code>、<code>poles</code> 为复零点、复极点，<code>gain</code> 为增益。 |

> [!NOTE]
>
> 传递函数为 `H(s) = k * prod(s - zi) / prod(s - pj)`，系数经 `controllable_canonical_form` 转成状态空间实现。输入 `u` 与输出 `y` 为标量，状态 `x` 维数为 `len(poles)`。

```python
@fr.system
def Sys():
    u = fr.input("u", (1,))
    cfg = ZeroPoleConfig(poles=[-1.0], gain=2.0)
    zero_pole = ZeroPole(cfg, name="zero_pole")
    u >> zero_pole.u
    fr.export(y=zero_pole.y)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/zero_pole.py:28`

<a id="zeropoleconfig"></a>

### `ZeroPoleConfig`

```python
class ZeroPoleConfig(BaseModel)
```

零极点形式的编译期配置。

<a id="zeropoleconfig-zeros"></a>

#### `zeros`

```python
zeros: list[complex] = []
```

零点位置列表，可为空表示没有零点。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/zero_pole.py:17`

<a id="zeropoleconfig-poles"></a>

#### `poles`

```python
poles: list[complex] = []
```

极点位置列表，长度决定状态向量维数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/zero_pole.py:19`

<a id="zeropoleconfig-gain"></a>

#### `gain`

```python
gain: float = 1.0
```

系统增益 `k`，默认 1.0。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/zero_pole.py:21`

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/zero_pole.py:14`
