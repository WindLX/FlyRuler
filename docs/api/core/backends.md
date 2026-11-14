# fly_ruler_core.backends

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

提供内置生成后端和文件草稿扩展协议。

## 公开成员

| 名称                  | 类型 | 定义位置 |
| --------------------- | ---- | -------- |
| [`Backend`](#backend) | 类   | 本页     |
| [`casadi`](#casadi)   | 属性 | 本页     |
| [`jax`](#jax)         | 属性 | 本页     |
| [`numpy`](#numpy)     | 属性 | 本页     |

## 定义

<a id="backend"></a>

### `Backend`

```python
class Backend(name: str, codegen_factory: Callable[[], BackendGenerator], runtime_factory: Callable[[], BackendRuntime[ArrayT]], options: Mapping[str, str] = dict())
```

将生成器工厂与同名的执行提供者工厂配对。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>name</code> | <code>str</code> | <code>—</code> | 参与目标身份的稳定名称；执行提供者必须使用同一名称。 |
| <code>codegen_factory</code> | <code>Callable[[], BackendGenerator]</code> | <code>—</code> | 为一次生成操作创建文件生成器，不创建运行实例。 |
| <code>runtime_factory</code> | <code>Callable[[], BackendRuntime[ArrayT]]</code> | <code>—</code> | 提供已有目标的绑定能力；各次绑定独立拥有运行资源。 |
| <code>options</code> | <code>Mapping[str, str]</code> | <code>dict()</code> | 影响数值实现的字符串选项，构造时复制并固定为只读映射。 |

<a id="backend-name"></a>

#### `name`

```python
name: str
```

参与目标身份的稳定后端名称。

实现位置：`packages/fly_ruler/python/fly_ruler_core/backends.py:34`

<a id="backend-codegen_factory"></a>

#### `codegen_factory`

```python
codegen_factory: Callable[[], BackendGenerator]
```

创建只写生成文件的新生成器。

实现位置：`packages/fly_ruler/python/fly_ruler_core/backends.py:36`

<a id="backend-runtime_factory"></a>

#### `runtime_factory`

```python
runtime_factory: Callable[[], BackendRuntime[ArrayT]]
```

取得可独立使用的执行提供者。

实现位置：`packages/fly_ruler/python/fly_ruler_core/backends.py:38`

<a id="backend-options"></a>

#### `options`

```python
options: Mapping[str, str] = field(default_factory=dict)
```

后端数值选项；绑定时须与保存目标一致。

实现位置：`packages/fly_ruler/python/fly_ruler_core/backends.py:40`

<a id="backend-create_codegen"></a>

#### `create_codegen`

```python
def create_codegen() -> BackendGenerator
```

创建新的文件生成器。

**返回**

| 类型                          | 说明                           |
| ----------------------------- | ------------------------------ |
| <code>BackendGenerator</code> | 实现文件生成协议的后端生成器。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/backends.py:47`

<a id="backend-__init__"></a>

#### `__init__`

```python
def __init__(name: str, codegen_factory: Callable[[], BackendGenerator], runtime_factory: Callable[[], BackendRuntime[ArrayT]], options: Mapping[str, str] = dict()) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/backends.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/backends.py:23`

<a id="casadi"></a>

### `casadi`

```python
casadi: Backend[CasadiDMArray] = Backend('casadi', _casadi_codegen, _casadi_runtime)
```

使用 CasADi 方言构建可保存的符号图。

实现位置：`packages/fly_ruler/python/fly_ruler_core/backends.py:102`

<a id="jax"></a>

### `jax`

```python
jax: Backend[JaxArray] = Backend('jax', _jax_codegen, _jax_runtime)
```

生成 JAX 数组方言的 Python 源码。

实现位置：`packages/fly_ruler/python/fly_ruler_core/backends.py:100`

<a id="numpy"></a>

### `numpy`

```python
numpy: Backend[NumpyArray] = Backend('numpy', _numpy_codegen, _numpy_runtime)
```

生成 NumPy 数组方言的 Python 源码。

实现位置：`packages/fly_ruler/python/fly_ruler_core/backends.py:98`
