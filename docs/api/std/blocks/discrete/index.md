# fly_ruler_std.blocks.discrete

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

离散时间 Block。

## 公开成员

| 名称                                          | 类型 | 定义位置 |
| --------------------------------------------- | ---- | -------- |
| [`Delay`](#delay)                             | 函数 | 本页     |
| [`DelayConfig`](#delayconfig)                 | 类   | 本页     |
| [`Memory`](#memory)                           | 函数 | 本页     |
| [`MemoryConfig`](#memoryconfig)               | 类   | 本页     |
| [`StateSpace`](#statespace)                   | 函数 | 本页     |
| [`StateSpaceConfig`](#statespaceconfig)       | 类   | 本页     |
| [`LPVStateSpace`](#lpvstatespace)             | 函数 | 本页     |
| [`LPVStateSpaceConfig`](#lpvstatespaceconfig) | 类   | 本页     |

## 定义

<a id="delay"></a>

### `Delay`

```python
def Delay(cfg: DelayConfig = _DEFAULT_DELAY_CONFIG) -> None
```

构造用移位寄存器实现 N 步延迟的离散 Block。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>DelayConfig</code> | <code>_DEFAULT_DELAY_CONFIG</code> | 延迟配置，<code>steps</code> 为延迟步数，<code>shape</code> 为输入信号形状。 |

> [!NOTE]
>
> 离散状态 `buffer` 形状为 `(steps, prod(shape))`，输入 `u` 形状为 `shape`。每个采样步把输入移入队首、整体后移一位，输出 `y` 取队尾元素并恢复成 `shape`。`initial_value` 是每个缓冲区行的初值；初态按 `(steps, prod(shape))` 展开并重复该行。它是离散状态默认值， `model.xd.build()` 使用它，显式提供 `buffer` 时则以调用方值为准；它不会在运行时重置状态。

```python
@fr.system
def Sys():
    u = fr.input("u", (1,))
    delay = Delay("delay", DelayConfig(shape=(1,), steps=2))
    u >> delay.u
    fr.export(y=delay.y)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/discrete/delay.py:55`

<a id="delayconfig"></a>

### `DelayConfig`

```python
class DelayConfig(BaseModel)
```

离散延迟的编译期配置。

<a id="delayconfig-steps"></a>

#### `steps`

```python
steps: int = 1
```

延迟步数，必须为正整数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/discrete/delay.py:21`

<a id="delayconfig-shape"></a>

#### `shape`

```python
shape: tuple[int,] | tuple[int, int] = (1,)
```

输入信号形状，支持一维或二维且各维为正整数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/discrete/delay.py:23`

<a id="delayconfig-initial_value"></a>

#### `initial_value`

```python
initial_value: list[float] | list[list[float]] | None = None
```

每个延迟步的输入形状初值；`None` 表示全零。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/discrete/delay.py:27`

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/discrete/delay.py:18`

<a id="memory"></a>

### `Memory`

```python
def Memory(cfg: MemoryConfig = _DEFAULT_MEMORY_CONFIG) -> None
```

构造输出上一采样步输入的单步记忆元。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>MemoryConfig</code> | <code>_DEFAULT_MEMORY_CONFIG</code> | 记忆元配置，<code>shape</code> 为输入信号形状，<code>sample_at</code> 选择候选采样阶段。 |

> [!NOTE]
>
> 离散状态 `mem` 与输入 `input` 同形。每个采样步把当前输入写入 `mem`，输出 `output` 为写入前的值。`initial_value` 是离散状态 `mem` 的声明默认值：`model.xd.build()` 使用它，显式提供 `mem` 状态值时则以调用方值为准；它不会在运行时重置状态。默认 `sample_at="end"` 采样积分端点输入；`"start"` 采样步初输入。两者都在积分后提交，整个 RK 区间及返回输出始终读取旧记忆值。

```python
@fr.system
def Sys():
    u = fr.input("u", (1,))
    mem = Memory("mem", MemoryConfig(shape=(1,)))
    u >> mem.input
    fr.export(y=mem.output)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/discrete/memory.py:58`

<a id="memoryconfig"></a>

### `MemoryConfig`

```python
class MemoryConfig(BaseModel)
```

单步记忆元的编译期配置。

<a id="memoryconfig-shape"></a>

#### `shape`

```python
shape: tuple[int,] | tuple[int, int] = (1,)
```

输入信号形状，支持一维或二维且各维为正整数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/discrete/memory.py:23`

<a id="memoryconfig-initial_value"></a>

#### `initial_value`

```python
initial_value: list[float] | list[list[float]] | None = None
```

离散状态初值，必须与 `shape` 完全一致；`None` 表示全零。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/discrete/memory.py:27`

<a id="memoryconfig-sample_at"></a>

#### `sample_at`

```python
sample_at: Literal['start', 'end'] = 'end'
```

候选在主步步初或步末采样，默认步末；均在积分完成后提交。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/discrete/memory.py:32`

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/discrete/memory.py:20`

<a id="statespace"></a>

### `StateSpace`

```python
def StateSpace(cfg: StateSpaceConfig = _DEFAULT_STATE_SPACE_CONFIG) -> None
```

构造离散 SS：x[k+1]=A*x[k]+B*u[k]，y[k]=C*x[k]+D*u[k]。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>StateSpaceConfig</code> | <code>_DEFAULT_STATE_SPACE_CONFIG</code> | 与连续版共享配置类型，但 A/B 必须已经是离散矩阵。 可使用原 dense 运行参数，或配置中的固定矩阵与 sparse。 |

> [!NOTE]
>
> 状态位于 model.xd，默认零初值，完整路径为实例路径加 state_name。u:(m,)，y:(p,)，x_out:(n,) 读取当前离散状态，单位与状态相同。不声明连续状态。A/B/C/D 参数默认依次为零矩阵、零矩阵、矩形单位阵和零矩阵；固定矩阵不占 model.p。使用 sample_at="start" 计算步初更新候选，每次 discrete_fn 提交一次。continuous_fn 不推进状态；discrete_fn 返回 xd_next，同时 y 读取提交前的旧状态，不能把它当作 y[k+1]。若混合模型的输入随连续状态变化，返回 y 使用积分端点输入与旧离散状态。x_out 也读取提交前的旧离散状态；下一状态以 xd_next 为准。调用方须接住 xd_next。采样步长由调用方和 ModelSettings 管理，Block 不乘 dt 或自动 c2d。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/discrete/state_space.py:13`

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

构造离散 LPV：x[k+1]=Ad(rho[k])*x[k]+Bd(rho[k])*u[k]。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>LPVStateSpaceConfig</code> | <code>—</code> | 与连续 LPV 共享配置类型；A/B 字段填入已离散的 Ad/Bd 节点表， C/D 为输出节点表。sparse、插值、边界与元数据均在配置中。 |

> [!NOTE]
>
> 输入 u:(m,) 和 rho:(网格轴数,)，输出 y:(p,) 与 x_out:(n,)。状态位于 model.xd；x_out 单位与状态相同。输出 y=C(rho)*x+D(rho)*u 使用提交前的旧离散状态。sample_at="start" 在步初冻结更新候选的查询与输入，discrete_fn 提交一次并返回 xd_next；返回 y 不是提交后端点输出。x_out 也读取提交前旧状态，可用于用户外部计算 rho(x_out)。混合模型中若外部 rho/u 随连续状态变化，返回 y 使用积分端点的 rho/u，但仍使用旧离散状态。continuous_fn 不提交状态。不声明连续状态或矩阵运行参数，默认状态初值为零，可用 xd.build 覆盖。Block 只接受 cfg，无调度回调或内部 rho(x) helper，不自动离散化。dt 由调用方和 ModelSettings 管理，必须与外部准备离散矩阵的步长一致。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/discrete/lpv_state_space.py:11`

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
