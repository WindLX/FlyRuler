# fly_ruler_core.payloads

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

进程内对大体积数值声明载荷的所有权管理。

Rust 持有 FlyRuler 的结构化 IR，但大体积参数默认值与查表数据刻意不复制进该 IR。声明边界会把元素数大于 `DEFAULT_EXTERNALIZE_THRESHOLD` 的数组替换为紧凑的 `PayloadRef`；本模块保留连续的 ndarray，直到系统 artifact 把它一次性写入 `assets.npz`。

生命周期集中由 `PayloadRegistry` 管理，声明侧为 declaration -> externalize -> compact SystemIR -> collect -> assets.npz，恢复侧为 artifact restore -> load -> resolve -> runtime/codegen。

`PAYLOADS` 是进程内状态，不是用户缓存。持久化归属属于系统 artifact，新进程只有在 artifact 存储校验过 NPZ 校验和之后才会重建该注册表。

## 公开成员

| 名称 | 类型 | 定义位置 |
| --- | --- | --- |
| [`PayloadMode`](#payloadmode) | 类型别名 | 本页 |
| [`DEFAULT_EXTERNALIZE_THRESHOLD`](#default_externalize_threshold) | 属性 | 本页 |
| [`PayloadRef`](#payloadref) | 类 | 本页 |
| [`PayloadRegistry`](#payloadregistry) | 类 | 本页 |
| [`PAYLOADS`](#payloads) | 属性 | 本页 |

## 定义

<a id="payloadmode"></a>

### `PayloadMode`

```python
type PayloadMode = Literal['inline', 'external', 'metadata']
```

载荷序列化模式字面量。

实现位置：`packages/fly_ruler/python/fly_ruler_core/payloads.py:26`

<a id="default_externalize_threshold"></a>

### `DEFAULT_EXTERNALIZE_THRESHOLD`

```python
DEFAULT_EXTERNALIZE_THRESHOLD = 1024
```

数组元素数超过该值时外置为载荷引用。

实现位置：`packages/fly_ruler/python/fly_ruler_core/payloads.py:28`

<a id="payloadref"></a>

### `PayloadRef`

```python
class PayloadRef(TypedDict)
```

单个外置 ndarray 的 JSON 安全标识与形状元数据。

<a id="payloadref-kind"></a>

#### `kind`

```python
kind: str
```

声明种类。

实现位置：`packages/fly_ruler/python/fly_ruler_core/payloads.py:37`

<a id="payloadref-path"></a>

#### `path`

```python
path: str
```

声明路径。

实现位置：`packages/fly_ruler/python/fly_ruler_core/payloads.py:39`

<a id="payloadref-role"></a>

#### `role`

```python
role: str
```

声明角色。

实现位置：`packages/fly_ruler/python/fly_ruler_core/payloads.py:41`

<a id="payloadref-asset_key"></a>

#### `asset_key`

```python
asset_key: str
```

载荷在注册表与 NPZ 中的键。

实现位置：`packages/fly_ruler/python/fly_ruler_core/payloads.py:43`

<a id="payloadref-shape"></a>

#### `shape`

```python
shape: list[int]
```

数组形状。

实现位置：`packages/fly_ruler/python/fly_ruler_core/payloads.py:45`

<a id="payloadref-dtype"></a>

#### `dtype`

```python
dtype: str
```

数组元素类型。

实现位置：`packages/fly_ruler/python/fly_ruler_core/payloads.py:47`

<a id="payloadref-size"></a>

#### `size`

```python
size: int
```

数组元素数量。

实现位置：`packages/fly_ruler/python/fly_ruler_core/payloads.py:49`

<a id="payloadref-checksum"></a>

#### `checksum`

```python
checksum: str
```

数组内容的 sha256 校验和。

实现位置：`packages/fly_ruler/python/fly_ruler_core/payloads.py:51`

实现位置：`packages/fly_ruler/python/fly_ruler_core/payloads.py:32`

<a id="payloadregistry"></a>

### `PayloadRegistry`

```python
class PayloadRegistry()
```

在声明、代码生成与 artifact 恢复之间持有 ndarray 载荷。

容器递归放在这里，因为每个使用方都必须对「什么构成载荷引用」达成一致。core 的其余部分只会看到普通 Python 值或有类型的引用，不会直接访问底层字典。

<a id="payloadregistry-__init__"></a>

#### `__init__`

```python
def __init__() -> None
```

创建空的载荷注册表。

实现位置：`packages/fly_ruler/python/fly_ruler_core/payloads.py:63`

<a id="payloadregistry-is_ref"></a>

#### `is_ref`

```python
def is_ref(value: object) -> bool
```

判断值是否为载荷引用。

**参数**

| 名称               | 类型                | 默认值         | 说明         |
| ------------------ | ------------------- | -------------- | ------------ |
| <code>value</code> | <code>object</code> | <code>—</code> | 待判断的值。 |

**返回**

| 类型              | 说明                    |
| ----------------- | ----------------------- |
| <code>bool</code> | 值是载荷引用时为 True。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/payloads.py:68`

<a id="payloadregistry-externalize"></a>

#### `externalize`

```python
def externalize(value: object, *, kind: str, path: str, role: str, threshold: int = DEFAULT_EXTERNALIZE_THRESHOLD) -> object
```

返回内联列表，或登记大体积连续数值数组。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>value</code> | <code>object</code> | <code>—</code> | 待处理的声明值。 |
| <code>kind</code> | <code>str</code> | <code>—</code> | 声明种类。 |
| <code>path</code> | <code>str</code> | <code>—</code> | 声明路径。 |
| <code>role</code> | <code>str</code> | <code>—</code> | 声明角色。 |
| <code>threshold</code> | <code>int</code> | <code>DEFAULT_EXTERNALIZE_THRESHOLD</code> | 元素数上限，默认 <code>DEFAULT_EXTERNALIZE_THRESHOLD</code>。 |

**返回**

| 类型                | 说明                         |
| ------------------- | ---------------------------- |
| <code>object</code> | 内联列表、原始值或载荷引用。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/payloads.py:82`

<a id="payloadregistry-resolve"></a>

#### `resolve`

```python
def resolve(value: object) -> object
```

把嵌套的载荷引用替换为进程持有的 ndarray。

**参数**

| 名称               | 类型                | 默认值         | 说明         |
| ------------------ | ------------------- | -------------- | ------------ |
| <code>value</code> | <code>object</code> | <code>—</code> | 任意嵌套值。 |

**返回**

| 类型                | 说明                            |
| ------------------- | ------------------------------- |
| <code>object</code> | 引用已替换为 ndarray 的等价值。 |

**异常**

| 类型                  | 说明               |
| --------------------- | ------------------ |
| <code>KeyError</code> | 引用的载荷未注册。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/payloads.py:136`

<a id="payloadregistry-collect"></a>

#### `collect`

```python
def collect(value: object) -> dict[str, np.ndarray]
```

收集任意嵌套值引用到的唯一数组。

**参数**

| 名称               | 类型                | 默认值         | 说明         |
| ------------------ | ------------------- | -------------- | ------------ |
| <code>value</code> | <code>object</code> | <code>—</code> | 任意嵌套值。 |

**返回**

| 类型                               | 说明                      |
| ---------------------------------- | ------------------------- |
| <code>dict[str, np.ndarray]</code> | 载荷键到 ndarray 的映射。 |

**异常**

| 类型                  | 说明               |
| --------------------- | ------------------ |
| <code>KeyError</code> | 引用的载荷未注册。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/payloads.py:162`

<a id="payloadregistry-save"></a>

#### `save`

```python
def save(path: str | Path, arrays: Mapping[str, np.ndarray]) -> None
```

写入收集载荷的唯一持久 NPZ 表示。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>path</code> | <code>str \| Path</code> | <code>—</code> | 目标 NPZ 路径。 |
| <code>arrays</code> | <code>Mapping[str, np.ndarray]</code> | <code>—</code> | 载荷键到 ndarray 的映射。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/payloads.py:190`

<a id="payloadregistry-load"></a>

#### `load`

```python
def load(path: str | Path) -> None
```

从已校验的系统 artifact 注册数组。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>path</code> | <code>str \| Path</code> | <code>—</code> | 系统 artifact 的 NPZ 路径。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/payloads.py:204`

<a id="payloadregistry-for_json"></a>

#### `for_json`

```python
def for_json(value: object, *, mode: PayloadMode = 'external') -> object
```

把嵌套引用转换为内联值或轻量 JSON 摘要。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>value</code> | <code>object</code> | <code>—</code> | 任意嵌套值。 |
| <code>mode</code> | <code>PayloadMode</code> | <code>'external'</code> | 序列化模式，默认 "external"。 |

**返回**

| 类型                | 说明                   |
| ------------------- | ---------------------- |
| <code>object</code> | 转换后的 JSON 安全值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/payloads.py:214`

实现位置：`packages/fly_ruler/python/fly_ruler_core/payloads.py:55`

<a id="payloads"></a>

### `PAYLOADS`

```python
PAYLOADS = PayloadRegistry()
```

进程级载荷注册表。

实现位置：`packages/fly_ruler/python/fly_ruler_core/payloads.py:245`
