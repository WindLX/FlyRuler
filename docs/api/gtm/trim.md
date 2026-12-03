# fr_gtm.trim

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

以生产 GTM 方程和 std TrimSolver 求指定飞行条件的局部定常配平。

## 公开成员

| 名称                              | 类型 | 定义位置 |
| --------------------------------- | ---- | -------- |
| [`trim`](#trim)                   | 函数 | 本页     |
| [`GTMTrimResult`](#gtmtrimresult) | 类   | 本页     |

## 定义

<a id="trim"></a>

### `trim`

```python
def trim(model: RuntimeInstance[T], cfg: GTMConfig, *, altitude: float, tas: float, gamma: float | None = 0.0, psi: float | None = 0.0, phi: float | None = 0.0, p: T | None = None, guess: tuple[T, T, T] | None = None, paths: GTMPaths = _ROOT, aero_loads: AerodynamicLoads = aerodynamic_loads, verbose: bool = False) -> GTMTrimResult[T]
```

以 altitude/TAS/gamma/psi/phi 为目标求完整三轴直线配平。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>RuntimeInstance[T]</code> | <code>—</code> | 生产模型，必须与 cfg 对应；结果向量映射回该模型及后端。 |
| <code>cfg</code> | <code>GTMConfig</code> | <code>—</code> | 生产飞机配置，提供真实作动器/油门边界和发动机阶数。 |
| <code>altitude</code> | <code>float</code> | <code>—</code> | 正向上高度，m，固定 NED 位置为 (0,0,-altitude)。 |
| <code>tas</code> | <code>float</code> | <code>—</code> | 目标真空速，m/s，必须为正。 |
| <code>gamma</code> | <code>float \| None</code> | <code>0.0</code> | NED 航迹角，deg；None 表示自由。 |
| <code>psi</code> | <code>float \| None</code> | <code>0.0</code> | 机头偏航角，deg，不是地面航向角 chi；None 表示自由。 |
| <code>phi</code> | <code>float \| None</code> | <code>0.0</code> | 滚转角，deg；None 表示自由。侧滑角不额外固定。 |
| <code>p</code> | <code>T \| None</code> | <code>None</code> | 固定运行时参数，省略时用 model.p.default()。 |
| <code>guess</code> | <code>tuple[T, T, T] \| None</code> | <code>None</code> | 可选 (x,xd,u) 初猜；位置和零角速率仍按配平条件固定。 |
| <code>paths</code> | <code>GTMPaths</code> | <code>_ROOT</code> | 生产实例的路径目录。 |
| <code>aero_loads</code> | <code>AerodynamicLoads</code> | <code>aerodynamic_loads</code> | 构建生产 model 时使用的同一气动载荷回调。 |
| <code>verbose</code> | <code>bool</code> | <code>False</code> | 是否打印 NLP 求解过程。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>GTMTrimResult[T]</code> | GTMTrimResult，失败时保留求解器统计与实际残差，不放松指定条件。 |

**异常**

| 类型                    | 说明                              |
| ----------------------- | --------------------------------- |
| <code>ValueError</code> | 目标包含非有限值或 TAS 不大于零。 |

> [!NOTE]
>
> 内部用 CasADi 编译小型条件包装；编译使用临时工作区，不缓存配平答案。p/q/r 固定零，平动/转动加速度与内部状态导数为零，位置导数自由。gamma 非零时为给定高度处的局部爬升配平，不表示高度/大气永远不变；非零 phi 不自动引入协调转弯。输入扰动 d/n 固定零，风/不确定度由 p 提供。

实现位置：`models/fr_gtm/src/fr_gtm/trim.py:84`

<a id="gtmtrimresult"></a>

### `GTMTrimResult`

```python
class GTMTrimResult(x: T, xd: T, u: T, p: T, residuals: dict[str, float], solver: TrimResult)
```

配平结果，向量已按生产模型路径映射，可直接传回该模型。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>x</code> | <code>T</code> | 最优连续状态，目标模型后端类型。 |
| <code>xd</code> | <code>T</code> | 目标模型默认离散状态；GTM 当前为空。 |
| <code>u</code> | <code>T</code> | 最优输入，d/n 为零。 |
| <code>p</code> | <code>T</code> | 本次求解固定使用的完整运行时参数。 |
| <code>residuals</code> | <code>dict[str, float]</code> | 原物理量单位下的最大残差，含各目标及内部状态导数。 |
| <code>solver</code> | <code>TrimResult</code> | 未改写的 std TrimResult 与统计信息。 |

<a id="gtmtrimresult-x"></a>

#### `x`

```python
x: T
```

实现位置：`models/fr_gtm/src/fr_gtm/trim.py:69`

<a id="gtmtrimresult-xd"></a>

#### `xd`

```python
xd: T
```

实现位置：`models/fr_gtm/src/fr_gtm/trim.py:70`

<a id="gtmtrimresult-u"></a>

#### `u`

```python
u: T
```

实现位置：`models/fr_gtm/src/fr_gtm/trim.py:71`

<a id="gtmtrimresult-p"></a>

#### `p`

```python
p: T
```

实现位置：`models/fr_gtm/src/fr_gtm/trim.py:72`

<a id="gtmtrimresult-residuals"></a>

#### `residuals`

```python
residuals: dict[str, float]
```

实现位置：`models/fr_gtm/src/fr_gtm/trim.py:73`

<a id="gtmtrimresult-solver"></a>

#### `solver`

```python
solver: TrimResult
```

实现位置：`models/fr_gtm/src/fr_gtm/trim.py:74`

<a id="gtmtrimresult-success"></a>

#### `success`

```python
success: bool
```

求解器成功且物理/内部状态/目标残差均达到 1e-6。

实现位置：`models/fr_gtm/src/fr_gtm/trim.py:77`

<a id="gtmtrimresult-__init__"></a>

#### `__init__`

```python
def __init__(x: T, xd: T, u: T, p: T, residuals: dict[str, float], solver: TrimResult) -> None
```

实现位置：`models/fr_gtm/src/fr_gtm/trim.py`

实现位置：`models/fr_gtm/src/fr_gtm/trim.py:56`
