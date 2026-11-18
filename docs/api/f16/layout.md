# fr_f16.layout

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

F-16 物理通道与可重定位路径，不缓存 SDK 向量偏移。

## 公开成员

| 名称                    | 类型 | 定义位置 |
| ----------------------- | ---- | -------- |
| [`F16Paths`](#f16paths) | 类   | 本页     |
| [`U_INDEX`](#u_index)   | 属性 | 本页     |
| [`U_DIM`](#u_dim)       | 属性 | 本页     |
| [`D_DIM`](#d_dim)       | 属性 | 本页     |
| [`Y_INDEX`](#y_index)   | 属性 | 本页     |
| [`Y_DIM`](#y_dim)       | 属性 | 本页     |
| [`N_DIM`](#n_dim)       | 属性 | 本页     |

## 定义

<a id="f16paths"></a>

### `F16Paths`

```python
class F16Paths(root: str = 'Root', io_root: str | None = None)
```

实例路径与独立的父系统 I/O 根。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>root</code> | <code>str</code> | 物理实例路径，例如 Root.aircraft。 |
| <code>io_root</code> | <code>str \| None</code> | 转接标准 u/d/n/y/clean_y 的父路径，省略则使用 root。 |

<a id="f16paths-root"></a>

#### `root`

```python
root: str = 'Root'
```

实现位置：`models/fr_f16/src/fr_f16/layout.py:145`

<a id="f16paths-io_root"></a>

#### `io_root`

```python
io_root: str | None = None
```

实现位置：`models/fr_f16/src/fr_f16/layout.py:146`

<a id="f16paths-x"></a>

#### `x`

```python
x: _XPaths
```

返回 x 空间完整路径。

实现位置：`models/fr_f16/src/fr_f16/layout.py:149`

<a id="f16paths-u"></a>

#### `u`

```python
u: _UPaths
```

返回 u 空间完整路径。

实现位置：`models/fr_f16/src/fr_f16/layout.py:168`

<a id="f16paths-y"></a>

#### `y`

```python
y: _YPaths
```

返回 y 空间完整路径。

实现位置：`models/fr_f16/src/fr_f16/layout.py:177`

<a id="f16paths-p"></a>

#### `p`

```python
p: _PPaths
```

返回 p 空间完整路径。

实现位置：`models/fr_f16/src/fr_f16/layout.py:189`

<a id="f16paths-effects"></a>

#### `effects`

```python
effects: _EffectsPaths
```

返回 effects 空间完整路径。

实现位置：`models/fr_f16/src/fr_f16/layout.py:205`

<a id="f16paths-__init__"></a>

#### `__init__`

```python
def __init__(root: str = 'Root', io_root: str | None = None) -> None
```

实现位置：`models/fr_f16/src/fr_f16/layout.py`

实现位置：`models/fr_f16/src/fr_f16/layout.py:136`

<a id="u_index"></a>

### `U_INDEX`

```python
U_INDEX: Final = MappingProxyType({'thrust': 0, 'elevator': 1, 'aileron': 2, 'rudder': 3})
```

输入控制通道，单位 N、rad、rad、rad。

实现位置：`models/fr_f16/src/fr_f16/layout.py:8`

<a id="u_dim"></a>

### `U_DIM`

```python
U_DIM: Final = 4
```

物理控制通道数。

实现位置：`models/fr_f16/src/fr_f16/layout.py:12`

<a id="d_dim"></a>

### `D_DIM`

```python
D_DIM: Final = 4
```

Dryden 激励通道数。

实现位置：`models/fr_f16/src/fr_f16/layout.py:14`

<a id="y_index"></a>

### `Y_INDEX`

```python
Y_INDEX: Final = MappingProxyType({'north': 0, 'east': 1, 'down': 2, 'velocity_north': 3, 'velocity_east': 4, 'velocity_down': 5, 'roll': 6, 'pitch': 7, 'yaw': 8, 'p': 9, 'q': 10, 'r': 11, 'specific_force_x': 12, 'specific_force_y': 13, 'specific_force_z': 14, 'alpha': 15, 'beta': 16, 'tas': 17, 'qbar': 18, 'thrust': 19, 'elevator': 20, 'aileron': 21, 'rudder': 22})
```

23 路物理观测的语义下标；包含实际作动器状态，不包含命令。

实现位置：`models/fr_f16/src/fr_f16/layout.py:16`

<a id="y_dim"></a>

### `Y_DIM`

```python
Y_DIM: Final = 23
```

单个 clean_y/y 的长度。

实现位置：`models/fr_f16/src/fr_f16/layout.py:44`

<a id="n_dim"></a>

### `N_DIM`

```python
N_DIM: Final = Y_DIM
```

标准化测量噪声通道数。

实现位置：`models/fr_f16/src/fr_f16/layout.py:46`
