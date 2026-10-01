# fly_ruler_core.api.definitions

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

`@fr.block` 与 `@fr.system` 装饰器。

把 Python 函数包装为 `BlockDefinition` 或 `SystemDefinition`。在 `@fr.system` 函数体内调用时创建追踪子作用域，所有声明直接写入 Rust `PyIrBuilder`，不需要 Python 侧 IR 聚合。

## 公开成员

| 名称                                    | 类型 | 定义位置 |
| --------------------------------------- | ---- | -------- |
| [`first_config`](#first_config)         | 函数 | 本页     |
| [`BlockDefinition`](#blockdefinition)   | 类   | 本页     |
| [`SystemDefinition`](#systemdefinition) | 类   | 本页     |
| [`block`](#block)                       | 函数 | 本页     |
| [`system`](#system)                     | 函数 | 本页     |

## 定义

<a id="first_config"></a>

### `first_config`

```python
def first_config(args: tuple[Any, ...], kwargs: Mapping[str, Any]) -> BaseModel | None
```

从位置参数与关键字参数中取出第一个 `BaseModel` 实例。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>args</code> | <code>tuple[Any, ...]</code> | <code>—</code> | 位置参数，按顺序检查每个元素。 |
| <code>kwargs</code> | <code>Mapping[str, Any]</code> | <code>—</code> | 关键字参数，按插入顺序检查每个值。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>BaseModel \| None</code> | BaseModel \| None: 找到的配置实例，没有时返回 <code>None</code>。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/definitions.py:23`

<a id="blockdefinition"></a>

### `BlockDefinition`

```python
class BlockDefinition(fn: Callable[..., object])
```

装饰后的组件定义。

在 `@fr.system` 作用域内调用时创建子作用域并把组件声明写入 Rust `PyIrBuilder`，返回供用户引用端口的 `PyBlockHandle`。

**运算符**

| 运算符          | 方法                  | 说明                           |
| --------------- | --------------------- | ------------------------------ |
| <code>()</code> | <code>**call**</code> | 在 system 作用域内实例化组件。 |

<a id="blockdefinition-__init__"></a>

#### `__init__`

```python
def __init__(fn: Callable[..., object])
```

包装 `@fr.block` 装饰的函数。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>fn</code> | <code>Callable[..., object]</code> | <code>—</code> | 组件函数，调用时其函数体在新的块作用域内执行。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/definitions.py:54`

<a id="blockdefinition-fn"></a>

#### `fn`

```python
fn = fn
```

被装饰的组件函数本体。

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/definitions.py:60`

<a id="blockdefinition-type_id"></a>

#### `type_id`

```python
type_id = fn.__name__
```

组件类型标识，取组件函数的限定名。

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/definitions.py:62`

<a id="blockdefinition-config"></a>

#### `Config`

```python
Config = self._infer_config_class(fn)
```

组件配置类，从函数签名中带 `BaseModel` 默认值或标注的参数推断。

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/definitions.py:66`

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/definitions.py:47`

<a id="systemdefinition"></a>

### `SystemDefinition`

```python
class SystemDefinition(fn: Callable[..., object])
```

装饰后的系统定义。

作为顶级系统调用时创建新的系统 IR builder；嵌套在另一个系统定义内调用时创建子系统并附加到父 builder。

**运算符**

| 运算符          | 方法                  | 说明                               |
| --------------- | --------------------- | ---------------------------------- |
| <code>()</code> | <code>**call**</code> | 创建系统 IR builder 或嵌套子系统。 |

<a id="systemdefinition-__init__"></a>

#### `__init__`

```python
def __init__(fn: Callable[..., object])
```

包装 `@fr.system` 装饰的函数。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>fn</code> | <code>Callable[..., object]</code> | <code>—</code> | 系统函数，调用时其函数体在当前系统作用域内执行。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/definitions.py:111`

<a id="systemdefinition-fn"></a>

#### `fn`

```python
fn = fn
```

被装饰的系统函数本体。

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/definitions.py:117`

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/definitions.py:104`

<a id="block"></a>

### `block`

```python
def block(fn: Callable[..., object]) -> BlockDefinition
```

把函数装饰为 FlyRuler Block 定义。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>fn</code> | <code>Callable[..., object]</code> | <code>—</code> | 组件函数，函数体内的声明写入块作用域。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>BlockDefinition</code> | 供 <code>@fr.system</code> 内实例化的组件定义。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/definitions.py:170`

<a id="system"></a>

### `system`

```python
def system(fn: Callable[..., object]) -> SystemDefinition
```

把函数装饰为 FlyRuler 系统定义。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>fn</code> | <code>Callable[..., object]</code> | <code>—</code> | 系统函数，函数体内的声明写入系统作用域。 |

**返回**

| 类型                          | 说明                                       |
| ----------------------------- | ------------------------------------------ |
| <code>SystemDefinition</code> | 可创建 IR builder 或嵌套子系统的系统定义。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/definitions.py:182`
