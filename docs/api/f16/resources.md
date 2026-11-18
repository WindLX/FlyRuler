# fr_f16.resources

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

打包在包资源中的 F-16 气动数据表加载工具。

`.dat` 文件保存 pyf16 的列主序张量，加载时按 `order="F"` 重排，使张量索引顺序与源 C 代码一致。`ALPHA1`~`DH2` 是各表的坐标轴向量名。

## 公开成员

| 名称                          | 类型 | 定义位置 |
| ----------------------------- | ---- | -------- |
| [`ALPHA1`](#alpha1)           | 属性 | 本页     |
| [`ALPHA2`](#alpha2)           | 属性 | 本页     |
| [`BETA1`](#beta1)             | 属性 | 本页     |
| [`DH1`](#dh1)                 | 属性 | 本页     |
| [`DH2`](#dh2)                 | 属性 | 本页     |
| [`load_axis`](#load_axis)     | 函数 | 本页     |
| [`load_table`](#load_table)   | 函数 | 本页     |
| [`load_vector`](#load_vector) | 函数 | 本页     |

## 定义

<a id="alpha1"></a>

### `ALPHA1`

```python
ALPHA1 = 'ALPHA1.dat'
```

迎角坐标轴，`-20`~`90` deg，20 个点，用于覆盖失速后的大迎角表。

实现位置：`models/fr_f16/src/fr_f16/resources.py:60`

<a id="alpha2"></a>

### `ALPHA2`

```python
ALPHA2 = 'ALPHA2.dat'
```

迎角坐标轴，`-20`~`45` deg，14 个点，用于常规迎角范围的表。

实现位置：`models/fr_f16/src/fr_f16/resources.py:62`

<a id="beta1"></a>

### `BETA1`

```python
BETA1 = 'BETA1.dat'
```

侧滑角坐标轴，`-30`~`30` deg，19 个点，非等间距。

实现位置：`models/fr_f16/src/fr_f16/resources.py:64`

<a id="dh1"></a>

### `DH1`

```python
DH1 = 'DH1.dat'
```

升降舵偏度坐标轴，`-25`~`25` deg，5 个点，用于俯仰主操纵表。

实现位置：`models/fr_f16/src/fr_f16/resources.py:66`

<a id="dh2"></a>

### `DH2`

```python
DH2 = 'DH2.dat'
```

升降舵偏度坐标轴，`-25`~`25` deg，3 个点，用于稀疏的偏航/滚转表。

实现位置：`models/fr_f16/src/fr_f16/resources.py:68`

<a id="load_axis"></a>

### `load_axis`

```python
def load_axis(name: str) -> NDArray[np.float64]
```

读取并校验严格递增的标定轴。

**参数**

| 名称              | 类型             | 默认值         | 说明             |
| ----------------- | ---------------- | -------------- | ---------------- |
| <code>name</code> | <code>str</code> | <code>—</code> | 包资源轴文件名。 |

**返回**

| 类型                             | 说明                           |
| -------------------------------- | ------------------------------ |
| <code>NDArray[np.float64]</code> | 至少两个有限点的只读一维数组。 |

**异常**

| 类型                    | 说明                       |
| ----------------------- | -------------------------- |
| <code>ValueError</code> | 轴点不足或顺序未严格递增。 |

实现位置：`models/fr_f16/src/fr_f16/resources.py:72`

<a id="load_table"></a>

### `load_table`

```python
def load_table(name: str, shape: tuple[int, ...]) -> NDArray[np.float64]
```

按源 C 代码的列主序约定读取 pyf16 张量。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>name</code> | <code>str</code> | <code>—</code> | 资源文件名，例如 <code>"CX0120_ALPHA1_BETA1_DH1_201.dat"</code>。 |
| <code>shape</code> | <code>tuple[int, ...]</code> | <code>—</code> | 目标张量形状，其元素总数必须等于表值个数。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>NDArray[np.float64]</code> | 形状为 <code>shape</code> 的 <code>float64</code> 数组，按 <code>order="F"</code> 重排。 |

**异常**

| 类型                    | 说明                                             |
| ----------------------- | ------------------------------------------------ |
| <code>ValueError</code> | 表值个数与 <code>shape</code> 的元素总数不一致。 |

实现位置：`models/fr_f16/src/fr_f16/resources.py:38`

<a id="load_vector"></a>

### `load_vector`

```python
def load_vector(name: str) -> NDArray[np.float64]
```

从包资源读取一维 `.dat` 向量。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>name</code> | <code>str</code> | <code>—</code> | 资源文件名，例如 <code>"ALPHA1.dat"</code>。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>NDArray[np.float64]</code> | 按空白分隔解析出的一维 <code>float64</code> 数组。 |

**异常**

| 类型                    | 说明                     |
| ----------------------- | ------------------------ |
| <code>ValueError</code> | 资源为空或包含非有限值。 |

实现位置：`models/fr_f16/src/fr_f16/resources.py:16`
