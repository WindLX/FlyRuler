# fly_ruler_core.model.initialization

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

统一显式默认值解析与规范行优先初始缓冲区。

## 公开成员

| 名称                                          | 类型     | 定义位置 |
| --------------------------------------------- | -------- | -------- |
| [`ModelInitialization`](#modelinitialization) | 类       | 本页     |
| [`InitialSpace`](#initialspace)               | 类型别名 | 本页     |

## 定义

<a id="modelinitialization"></a>

### `ModelInitialization`

```python
class ModelInitialization
```

模型拥有的初始化规则；数值按需解析，每次返回独立可写副本。

不隐式归一化流形，不持有仿真状态。缺失默认值的切片填零，矩阵按行优先展平。外置数组仍由模型 assets 拥有，不另建数值资产副本。

<a id="modelinitialization-defaults"></a>

#### `defaults`

```python
def defaults(space: InitialSpace) -> dict[str, NDArray[np.float64]]
```

解析一个空间的显式默认值，返回独立的宿主数组。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>space</code> | <code>InitialSpace</code> | <code>—</code> | x、xd 或 p；不是所有变量都声明了默认值。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>dict[str, NDArray[np.float64]]</code> | 完整路径到 float64 数组的映射，保留声明形状。 |

**异常**

| 类型                  | 说明                     |
| --------------------- | ------------------------ |
| <code>KeyError</code> | 空间无效或外置资产缺失。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/initialization.py:51`

<a id="modelinitialization-vector"></a>

#### `vector`

```python
def vector(space: InitialSpace) -> NDArray[np.float64]
```

按规范布局打包完整初始向量，未声明切片填零。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>space</code> | <code>InitialSpace</code> | <code>—</code> | x、xd 或 p。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>NDArray[np.float64]</code> | 独立可写的 (N,) float64 行优先向量；空空间返回 (0,)。 |

**异常**

| 类型                    | 说明                         |
| ----------------------- | ---------------------------- |
| <code>KeyError</code>   | 空间无效或外置资产缺失。     |
| <code>ValueError</code> | 默认值元素数与变量布局不符。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/initialization.py:75`

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/initialization.py:22`

<a id="initialspace"></a>

### `InitialSpace`

```python
type InitialSpace = Literal['x', 'xd', 'p']
```

允许声明默认值的连续状态、离散状态与参数空间。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/initialization.py:18`
