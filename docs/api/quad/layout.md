# fr_quad.layout

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

四旋翼通道语义与可重定位路径，不缓存 SDK 向量偏移。

## 公开成员

| 名称                          | 类型 | 定义位置 |
| ----------------------------- | ---- | -------- |
| [`QuadPaths`](#quadpaths)     | 类   | 本页     |
| [`ROTOR_ORDER`](#rotor_order) | 属性 | 本页     |
| [`U_DIM`](#u_dim)             | 属性 | 本页     |
| [`WIND_DIM`](#wind_dim)       | 属性 | 本页     |
| [`Y_DIM`](#y_dim)             | 属性 | 本页     |
| [`Y_INDEX`](#y_index)         | 属性 | 本页     |
| [`N_DIM`](#n_dim)             | 属性 | 本页     |

## 定义

<a id="quadpaths"></a>

### `QuadPaths`

```python
class QuadPaths(root: str = 'Root', io_root: str | None = None)
```

四旋翼实例和公开 I/O 的路径目录。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>root</code> | <code>str</code> | 物理实例路径，默认 Root；嵌套时例如 Root.aircraft。 |
| <code>io_root</code> | <code>str \| None</code> | 父系统转接公开输入输出时的路径，省略则与 root 相同。 |

> [!NOTE]
>
> 路径不随模型显示名称推测；状态大小与切空间大小由 SDK 布局读取。当前没有离散状态，使用 model.xd.build() 保留父系统默认值。

<a id="quadpaths-root"></a>

#### `root`

```python
root: str = 'Root'
```

实现位置：`models/fr_quad/src/fr_quad/layout.py:118`

<a id="quadpaths-io_root"></a>

#### `io_root`

```python
io_root: str | None = None
```

实现位置：`models/fr_quad/src/fr_quad/layout.py:119`

<a id="quadpaths-x"></a>

#### `x`

```python
x: _StatePaths
```

返回连续状态的完整路径。

实现位置：`models/fr_quad/src/fr_quad/layout.py:122`

<a id="quadpaths-u"></a>

#### `u`

```python
u: _InputPaths
```

返回命令、风与噪声的完整路径。

实现位置：`models/fr_quad/src/fr_quad/layout.py:133`

<a id="quadpaths-y"></a>

#### `y`

```python
y: _OutputPaths
```

返回物理观测的完整路径。

实现位置：`models/fr_quad/src/fr_quad/layout.py:141`

<a id="quadpaths-p"></a>

#### `p`

```python
p: _ParameterPaths
```

返回质量、载荷、重力与地面运行时参数路径。

实现位置：`models/fr_quad/src/fr_quad/layout.py:147`

<a id="quadpaths-effects"></a>

#### `effects`

```python
effects: _EffectPaths
```

返回各所有者声明的诊断路径。

实现位置：`models/fr_quad/src/fr_quad/layout.py:160`

<a id="quadpaths-__init__"></a>

#### `__init__`

```python
def __init__(root: str = 'Root', io_root: str | None = None) -> None
```

实现位置：`models/fr_quad/src/fr_quad/layout.py`

实现位置：`models/fr_quad/src/fr_quad/layout.py:105`

<a id="rotor_order"></a>

### `ROTOR_ORDER`

```python
ROTOR_ORDER: Final = ('FR', 'RL', 'FL', 'RR')
```

四元素旋翼数组顺序：右前、左后、左前、右后。

实现位置：`models/fr_quad/src/fr_quad/layout.py:9`

<a id="u_dim"></a>

### `U_DIM`

```python
U_DIM: Final = len(ROTOR_ORDER)
```

归一化电机指令通道数。

实现位置：`models/fr_quad/src/fr_quad/layout.py:11`

<a id="wind_dim"></a>

### `WIND_DIM`

```python
WIND_DIM: Final = 3
```

NED 外部风通道数。

实现位置：`models/fr_quad/src/fr_quad/layout.py:13`

<a id="y_dim"></a>

### `Y_DIM`

```python
Y_DIM: Final = len(Y_INDEX)
```

单个物理观测向量长度；不包含命令。

实现位置：`models/fr_quad/src/fr_quad/layout.py:39`

<a id="y_index"></a>

### `Y_INDEX`

```python
Y_INDEX: Final = MappingProxyType({'north': 0, 'east': 1, 'down': 2, 'velocity_north': 3, 'velocity_east': 4, 'velocity_down': 5, 'roll': 6, 'pitch': 7, 'yaw': 8, 'p': 9, 'q': 10, 'r': 11, 'specific_force_x': 12, 'specific_force_y': 13, 'specific_force_z': 14, 'rpm_fr': 15, 'rpm_rl': 16, 'rpm_fl': 17, 'rpm_rr': 18})
```

固定物理通道：m、m/s、rad、rad/s、m/s²、rpm；y 与 clean_y 顺序相同。

实现位置：`models/fr_quad/src/fr_quad/layout.py:15`

<a id="n_dim"></a>

### `N_DIM`

```python
N_DIM: Final = Y_DIM
```

标准化传感器噪声通道数，与物理观测逐项对应。

实现位置：`models/fr_quad/src/fr_quad/layout.py:41`
