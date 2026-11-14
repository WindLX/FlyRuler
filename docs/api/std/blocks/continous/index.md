# fly_ruler_std.blocks.continous

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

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
| [`LPVStateSpace`](#lpvstatespace)                     | 函数 | 本页     |
| [`LPVStateSpaceConfig`](#lpvstatespaceconfig)         | 类   | 本页     |
| [`TransferFunction`](#transferfunction)               | 函数 | 本页     |
| [`TransferFunctionConfig`](#transferfunctionconfig)   | 类   | 本页     |
| [`ZeroPole`](#zeropole)                               | 函数 | 本页     |
| [`ZeroPoleConfig`](#zeropoleconfig)                   | 类   | 本页     |

## 定义

<a id="boundedintegrator"></a>

### `BoundedIntegrator`

```python
def BoundedIntegrator(cfg: BoundedIntegratorConfig = _DEFAULT_CONFIG) -> None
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
    integrator = BoundedIntegrator("integrator", cfg)
    xdot >> integrator.xdot
    fr.export(x=integrator.x_out)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/integrator.py:28`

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

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/integrator.py:21`

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/integrator.py:18`

<a id="derivative"></a>

### `Derivative`

```python
def Derivative(cfg: DerivativeConfig = _DEFAULT_CONFIG) -> None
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
    derivative = Derivative("derivative", DerivativeConfig(xdim=1))
    u >> derivative.u
    fr.export(dy=derivative.dy)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/derivative.py:28`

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
def StateSpace(cfg: StateSpaceConfig = _DEFAULT_STATE_SPACE_CONFIG) -> None
```

构造普通连续 SS：dx = A @ x + B @ u，y = C @ x + D @ u。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>StateSpaceConfig</code> | <code>_DEFAULT_STATE_SPACE_CONFIG</code> | 维数、可选固定 A/B/C/D、固定矩阵的 sparse 及状态/端口元数据。 |

> [!NOTE]
>
> 不传固定矩阵时，保留 A/B/C/D 的运行参数、默认值及完整路径；默认依次为零矩阵、零矩阵、矩形单位阵和零矩阵。配置提供四矩阵时，经 fr.math.matrix 声明静态资源，不占 model.p。固定矩阵改值需要重新构建；运行参数仍可通过 model.p.build 修改。x_out 输出当前连续状态，形状 (xdim,)，单位与状态相同。discrete_fn 返回的 x_out 是积分后的连续状态。本 Block 不接收 LPV 表，也不自动进行 ZOH 离散化。

```python
@fr.system
def Sys():
    u = fr.input("u", (1,))
    plant = StateSpace("plant", StateSpaceConfig(xdim=2, udim=1, ydim=1))
    u >> plant.u
    fr.export(y=plant.y)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/state_space.py:145`

<a id="statespaceconfig"></a>

### `StateSpaceConfig`

```python
class StateSpaceConfig(BaseModel)
```

普通 SS 配置；四个固定矩阵一起提供，或全部省略以保留运行参数。

<a id="statespaceconfig-xdim"></a>

#### `xdim`

```python
xdim: int = 1
```

状态维数；固定矩阵用法自动推导，显式指定时必须一致。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/state_space.py:52`

<a id="statespaceconfig-udim"></a>

#### `udim`

```python
udim: int = 1
```

输入维数；固定矩阵用法自动推导，显式指定时必须一致。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/state_space.py:54`

<a id="statespaceconfig-ydim"></a>

#### `ydim`

```python
ydim: int = 1
```

输出维数；固定矩阵用法自动推导，显式指定时必须一致。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/state_space.py:56`

<a id="statespaceconfig-a"></a>

#### `A`

```python
A: list[list[float]] | None = None
```

固定状态矩阵 (n,n)；省略四矩阵时声明运行参数 A。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/state_space.py:58`

<a id="statespaceconfig-b"></a>

#### `B`

```python
B: list[list[float]] | None = None
```

固定输入矩阵 (n,m)；省略四矩阵时声明运行参数 B。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/state_space.py:60`

<a id="statespaceconfig-c"></a>

#### `C`

```python
C: list[list[float]] | None = None
```

固定输出矩阵 (p,n)；省略四矩阵时声明运行参数 C。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/state_space.py:62`

<a id="statespaceconfig-d"></a>

#### `D`

```python
D: list[list[float]] | None = None
```

固定直馈矩阵 (p,m)；省略四矩阵时声明运行参数 D。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/state_space.py:64`

<a id="statespaceconfig-sparse"></a>

#### `sparse`

```python
sparse: bool = False
```

仅压缩固定矩阵的严格零项；运行参数模式必须为 False。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/state_space.py:66`

<a id="statespaceconfig-state_name"></a>

#### `state_name`

```python
state_name: str = 'x'
```

状态名称，默认保留原 x 路径。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/state_space.py:68`

<a id="statespaceconfig-x_unit"></a>

#### `x_unit`

```python
x_unit: str = ''
```

状态单位，不做自动单位换算。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/state_space.py:70`

<a id="statespaceconfig-u_unit"></a>

#### `u_unit`

```python
u_unit: str = ''
```

控制输入单位。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/state_space.py:72`

<a id="statespaceconfig-y_unit"></a>

#### `y_unit`

```python
y_unit: str = ''
```

输出单位。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/state_space.py:74`

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/state_space.py:49`

<a id="lpvstatespace"></a>

### `LPVStateSpace`

```python
def LPVStateSpace(cfg: LPVStateSpaceConfig) -> None
```

构造外部调度连续 LPV：dx=A(rho)x+B(rho)u，y=C(rho)x+D(rho)u。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>LPVStateSpaceConfig</code> | <code>—</code> | 必填网格和 A/B/C/D 节点数组、插值/边界策略、sparse 与端口元数据。 |

> [!NOTE]
>
> 维数从表推导；输入 u:(m,) 与 rho:(网格轴数,)，输出 y:(p,)，连续状态 x:(n,)（名称可配置），x_out:(n,) 输出当前状态，单位与 x 相同；不声明矩阵运行参数。所有表经 matrix_table 声明，矩阵乘法与 AD 由 core 处理。linear 内部节点取右胞；extrapolate 延续端胞或端多项式。clamp 在表外的查询导数为零，分片交界处服从所选分支。标准 Block 不接收调度回调，也不提供内部状态调度函数。rho 由用户在外部计算；x_out 是直接状态输出，可以连接到用户调度 Block 再回接 rho，实现 rho(x_out)。不要用带直馈的 y 形成真实代数环。不自动离散化，ZOH 由调用者在外部处理。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/lpv_state_space.py:118`

<a id="lpvstatespaceconfig"></a>

### `LPVStateSpaceConfig`

```python
class LPVStateSpaceConfig(BaseModel)
```

LPV 节点数据、插值策略与端口元数据。

> [!NOTE]
>
> grids 和 A/B/C/D 是必填静态 NumPy 数组，float64 输入不复制为列表。配置用于 Python 声明，不把数组或函数展开到 TOML/JSON；保存模型使用 artifacts.save 与 runtime.bind，从最终 IR 和资源恢复，不要求保留配置对象。数组按只读数据使用，配置完成后不要原地修改。

<a id="lpvstatespaceconfig-grids"></a>

#### `grids`

```python
grids: tuple[NDArray[np.float64], ...]
```

按调度坐标顺序排列的非空网格轴元组，每轴有限且严格递增。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/lpv_state_space.py:32`

<a id="lpvstatespaceconfig-a"></a>

#### `A`

```python
A: NDArray[np.float64]
```

状态节点表，形状 (*grid_shape,n,n)；离散版传入已离散的 Ad。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/lpv_state_space.py:34`

<a id="lpvstatespaceconfig-b"></a>

#### `B`

```python
B: NDArray[np.float64]
```

输入节点表，形状 (*grid_shape,n,m)；离散版传入已离散的 Bd。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/lpv_state_space.py:36`

<a id="lpvstatespaceconfig-c"></a>

#### `C`

```python
C: NDArray[np.float64]
```

输出节点表，形状 (*grid_shape,p,n)。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/lpv_state_space.py:38`

<a id="lpvstatespaceconfig-d"></a>

#### `D`

```python
D: NDArray[np.float64]
```

直馈节点表，形状 (*grid_shape,p,m)。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/lpv_state_space.py:40`

<a id="lpvstatespaceconfig-method"></a>

#### `method`

```python
method: Literal['linear', 'cubic'] = 'linear'
```

节点插值方法，linear 每轴至少两点，cubic 每轴至少四点。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/lpv_state_space.py:42`

<a id="lpvstatespaceconfig-boundary"></a>

#### `boundary`

```python
boundary: Literal['extrapolate', 'clamp'] = 'extrapolate'
```

表外延续端胞/端多项式，或裁切查询坐标。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/lpv_state_space.py:44`

<a id="lpvstatespaceconfig-sparse"></a>

#### `sparse`

```python
sparse: bool = False
```

删除所有节点均严格为零的位置；不按阈值或当前查询判零。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/lpv_state_space.py:46`

<a id="lpvstatespaceconfig-state_name"></a>

#### `state_name`

```python
state_name: str = 'x'
```

状态名称，默认 x。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/lpv_state_space.py:48`

<a id="lpvstatespaceconfig-rho_unit"></a>

#### `rho_unit`

```python
rho_unit: str = ''
```

外部调度向量单位，分量顺序与 grids 一致。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/lpv_state_space.py:50`

<a id="lpvstatespaceconfig-x_unit"></a>

#### `x_unit`

```python
x_unit: str = ''
```

状态单位，不做自动单位换算。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/lpv_state_space.py:52`

<a id="lpvstatespaceconfig-u_unit"></a>

#### `u_unit`

```python
u_unit: str = ''
```

控制输入单位。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/lpv_state_space.py:54`

<a id="lpvstatespaceconfig-y_unit"></a>

#### `y_unit`

```python
y_unit: str = ''
```

输出单位。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/lpv_state_space.py:56`

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/lpv_state_space.py:22`

<a id="transferfunction"></a>

### `TransferFunction`

```python
def TransferFunction(cfg: TransferFunctionConfig = _DEFAULT_CONFIG) -> None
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
    transfer = TransferFunction("transfer", cfg)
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
num: list[float]
```

分子系数 `[b0, b1, ..., bn]`，至少一个元素，首项对应最高次。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/transfer_funtion.py:17`

<a id="transferfunctionconfig-den"></a>

#### `den`

```python
den: list[float]
```

分母系数 `[1, a1, ..., an]`，至少两个元素，首项约定为 1。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/transfer_funtion.py:21`

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/transfer_funtion.py:14`

<a id="zeropole"></a>

### `ZeroPole`

```python
def ZeroPole(cfg: ZeroPoleConfig = _DEFAULT_CONFIG) -> None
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
    zero_pole = ZeroPole("zero_pole", cfg)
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
