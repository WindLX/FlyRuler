# fly_ruler_core.api.shape

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

公开声明与数学 API 共用的 shape 与 dtype 辅助工具。

把用户传入的维度、标量和数组字面量统一成 FFI 可接受的 `tuple[int, ...]` 与公开 `DType`，供声明函数和 `fr.math` 在写入 builder 之前调用。

## 公开成员

| 名称                              | 类型     | 定义位置 |
| --------------------------------- | -------- | -------- |
| [`ScalarLike`](#scalarlike)       | 类型别名 | 本页     |
| [`ArrayLike`](#arraylike)         | 类型别名 | 本页     |
| [`DeclValue`](#declvalue)         | 类型别名 | 本页     |
| [`normalize_dim`](#normalize_dim) | 函数     | 本页     |
| [`infer_dim`](#infer_dim)         | 函数     | 本页     |
| [`infer_dtype`](#infer_dtype)     | 函数     | 本页     |
| [`as_signal`](#as_signal)         | 函数     | 本页     |

## 定义

<a id="scalarlike"></a>

### `ScalarLike`

```python
type ScalarLike = int | float | bool
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/shape.py:14`

<a id="arraylike"></a>

### `ArrayLike`

```python
type ArrayLike = list[object] | tuple[object, ...]
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/shape.py:15`

<a id="declvalue"></a>

### `DeclValue`

```python
type DeclValue = Any
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/shape.py:19`

<a id="normalize_dim"></a>

### `normalize_dim`

```python
def normalize_dim(dim: Dimension) -> tuple[int, ...]
```

把公开维度写法归一化为 FFI 可接受的整数元组。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>dim</code> | <code>Dimension</code> | <code>—</code> | 维度，支持单个非负 int 或由 int 组成的 list/tuple。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>tuple[int, ...]</code> | tuple[int, ...]: 归一化后的维度元组，最多两维。 |

**异常**

| 类型                   | 说明                                         |
| ---------------------- | -------------------------------------------- |
| <code>TypeError</code> | 维度类型不受支持、超过两维或包含负数时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/shape.py:22`

<a id="infer_dim"></a>

### `infer_dim`

```python
def infer_dim(value: object) -> tuple[int, ...]
```

从声明值或参数默认值推断维度。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>value</code> | <code>object</code> | <code>—</code> | 用于推断的 <code>PySignal</code>、带 <code>shape</code> 的数组或 Python 字面量。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>tuple[int, ...]</code> | tuple[int, ...]: 推断出的维度元组，无法判断时返回 <code>(1,)</code>。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/shape.py:64`

<a id="infer_dtype"></a>

### `infer_dtype`

```python
def infer_dtype(value: object) -> DType
```

从声明值推断公开 `DType`。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>value</code> | <code>object</code> | <code>—</code> | 用于推断的 <code>PySignal</code>、带 <code>dtype</code> 的数组或 Python 字面量。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>DType</code> | 布尔值推断为 <code>"Bool"</code>，其余情况推断为 <code>"Float"</code>。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/shape.py:87`

<a id="as_signal"></a>

### `as_signal`

```python
def as_signal(value: DeclValue) -> PySignal
```

把 Python 字面量包装为常量 `PySignal` 表达式。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>value</code> | <code>DeclValue</code> | <code>—</code> | 已经是 <code>PySignal</code> 时原样返回，否则按字面量构造常量信号。 |

**返回**

| 类型                  | 说明                                     |
| --------------------- | ---------------------------------------- |
| <code>PySignal</code> | 可供声明函数与数学运算使用的信号表达式。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/shape.py:115`
