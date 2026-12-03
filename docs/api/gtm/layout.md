# fr_gtm.layout

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

GTM 通道索引与可重定位的完整变量路径。

## 公开成员

| 名称                            | 类型     | 定义位置 |
| ------------------------------- | -------- | -------- |
| [`GTMPaths`](#gtmpaths)         | 类       | 本页     |
| [`OutputAngles`](#outputangles) | 类型别名 | 本页     |
| [`ROOT_PATHS`](#root_paths)     | 属性     | 本页     |
| [`U_INDEX`](#u_index)           | 属性     | 本页     |
| [`U_DIM`](#u_dim)               | 属性     | 本页     |
| [`D_INDEX`](#d_index)           | 属性     | 本页     |
| [`D_DIM`](#d_dim)               | 属性     | 本页     |
| [`Y_INDEX`](#y_index)           | 属性     | 本页     |
| [`Y_DIM`](#y_dim)               | 属性     | 本页     |
| [`N_INDEX`](#n_index)           | 属性     | 本页     |
| [`N_DIM`](#n_dim)               | 属性     | 本页     |

## 定义

<a id="gtmpaths"></a>

### `GTMPaths`

```python
class GTMPaths(root: str = 'Root', io_root: str | None = None)
```

GTM 完整路径目录，属性均为普通字符串，不缓存偏移或状态维数。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>root</code> | <code>str</code> | <code>'Root'</code> | 默认 Root；嵌套实例例如 Root.aircraft。 |
| <code>io_root</code> | <code>str \| None</code> | <code>None</code> | 父系统公开接口前缀；省略时与 root 相同。 |

> [!NOTE]
>
> 当前没有离散状态路径；xd 直接使用 model.xd.build()。

<a id="gtmpaths-root"></a>

#### `root`

```python
root: str = 'Root'
```

生产 GTM 实例的完整路径前缀。

实现位置：`models/fr_gtm/src/fr_gtm/layout.py:183`

<a id="gtmpaths-io_root"></a>

#### `io_root`

```python
io_root: str | None = None
```

父系统转接了标准 u/d/n/y/clean_y 时，可显式指定该接口前缀。

实现位置：`models/fr_gtm/src/fr_gtm/layout.py:185`

<a id="gtmpaths-x"></a>

#### `x`

```python
x: _StatePaths
```

x 空间的路径目录。

实现位置：`models/fr_gtm/src/fr_gtm/layout.py:189`

<a id="gtmpaths-u"></a>

#### `u`

```python
u: _InputPaths
```

u 空间的路径目录。

实现位置：`models/fr_gtm/src/fr_gtm/layout.py:207`

<a id="gtmpaths-y"></a>

#### `y`

```python
y: _OutputPaths
```

y 空间的路径目录。

实现位置：`models/fr_gtm/src/fr_gtm/layout.py:216`

<a id="gtmpaths-p"></a>

#### `p`

```python
p: _ParameterPaths
```

p 空间的路径目录。

实现位置：`models/fr_gtm/src/fr_gtm/layout.py:224`

<a id="gtmpaths-effects"></a>

#### `effects`

```python
effects: _EffectPaths
```

effects 空间的路径目录。

实现位置：`models/fr_gtm/src/fr_gtm/layout.py:242`

<a id="gtmpaths-__init__"></a>

#### `__init__`

```python
def __init__(root: str = 'Root', io_root: str | None = None) -> None
```

实现位置：`models/fr_gtm/src/fr_gtm/layout.py`

实现位置：`models/fr_gtm/src/fr_gtm/layout.py:171`

<a id="outputangles"></a>

### `OutputAngles`

```python
type OutputAngles = Literal['deg', 'flight_rad', 'rad']
```

根观测角度表示；flight_rad 保留实际舵位的度制。

实现位置：`models/fr_gtm/src/fr_gtm/layout.py:57`

<a id="root_paths"></a>

### `ROOT_PATHS`

```python
ROOT_PATHS: Final = GTMPaths()
```

独立 Root 模型的默认路径。

实现位置：`models/fr_gtm/src/fr_gtm/layout.py:276`

<a id="u_index"></a>

### `U_INDEX`

```python
U_INDEX: Final[dict[str, int]] = {'elevator': 0, 'aileron': 1, 'rudder': 2, 'throttle': 3}
```

根输入通道名称到下标的映射。

实现位置：`models/fr_gtm/src/fr_gtm/layout.py:8`

<a id="u_dim"></a>

### `U_DIM`

```python
U_DIM: Final = len(U_INDEX)
```

根输入通道数。

实现位置：`models/fr_gtm/src/fr_gtm/layout.py:16`

<a id="d_index"></a>

### `D_INDEX`

```python
D_INDEX: Final[dict[str, int]] = {'dryden_nu': 0, 'dryden_nv': 1, 'dryden_nw': 2, 'dryden_np': 3}
```

Dryden 湍流噪声通道名称到下标的映射。

实现位置：`models/fr_gtm/src/fr_gtm/layout.py:20`

<a id="d_dim"></a>

### `D_DIM`

```python
D_DIM: Final = len(D_INDEX)
```

Dryden 湍流噪声通道数。

实现位置：`models/fr_gtm/src/fr_gtm/layout.py:29`

<a id="y_index"></a>

### `Y_INDEX`

```python
Y_INDEX: Final[dict[str, int]] = {'gamma': 0, 'alpha': 1, 'beta': 2, 'V': 3, 'altitude': 4, 'phi': 5, 'theta': 6, 'psi': 7, 'p': 8, 'q': 9, 'r': 10, 'nz': 11, 'qbar': 12, 'elevator': 13, 'aileron': 14, 'rudder': 15, 'throttle': 16}
```

物理传感器通道名称到下标的映射。

实现位置：`models/fr_gtm/src/fr_gtm/layout.py:33`

<a id="y_dim"></a>

### `Y_DIM`

```python
Y_DIM: Final = len(Y_INDEX)
```

物理传感器通道数。

实现位置：`models/fr_gtm/src/fr_gtm/layout.py:54`

<a id="n_index"></a>

### `N_INDEX`

```python
N_INDEX: Final[dict[str, int]] = Y_INDEX
```

噪声传感器通道名称到下标的映射。

实现位置：`models/fr_gtm/src/fr_gtm/layout.py:77`

<a id="n_dim"></a>

### `N_DIM`

```python
N_DIM: Final = len(N_INDEX)
```

噪声传感器通道数。

实现位置：`models/fr_gtm/src/fr_gtm/layout.py:80`
