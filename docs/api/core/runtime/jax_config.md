# fly_ruler_core.runtime.jax_config

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

可选 JAX 后端的进程启动配置。

JAX 在导入时选择设备并初始化 GPU 分配器。FlyRuler 因此把配置与模型数值设置分开暴露，并且只在导入 JAX 之前通过有文档的 JAX 环境变量应用它。

## 公开成员

| 名称                                              | 类型     | 定义位置 |
| ------------------------------------------------- | -------- | -------- |
| [`JaxPlatform`](#jaxplatform)                     | 类型别名 | 本页     |
| [`JaxAllocator`](#jaxallocator)                   | 类型别名 | 本页     |
| [`JaxRuntimePolicy`](#jaxruntimepolicy)           | 类       | 本页     |
| [`configure_jax_runtime`](#configure_jax_runtime) | 函数     | 本页     |

## 定义

<a id="jaxplatform"></a>

### `JaxPlatform`

```python
type JaxPlatform = Literal['cpu', 'gpu', 'tpu']
```

JAX 平台字面量。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/jax_config.py:22`

<a id="jaxallocator"></a>

### `JaxAllocator`

```python
type JaxAllocator = Literal['default', 'platform', 'bfc', 'cuda_async']
```

JAX 显存分配器字面量。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/jax_config.py:24`

<a id="jaxruntimepolicy"></a>

### `JaxRuntimePolicy`

```python
class JaxRuntimePolicy(platforms: tuple[JaxPlatform, ...] | None = None, preallocate: bool | None = None, memory_fraction: float | None = None, allocator: JaxAllocator | None = None, enable_x64: bool | None = None)
```

显式的进程级 JAX 初始化选项。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>platforms</code> | <code>tuple[JaxPlatform, ...] \| None</code> | <code>None</code> | 允许的 JAX 平台，默认 None 表示不设置。 |
| <code>preallocate</code> | <code>bool \| None</code> | <code>None</code> | 是否预分配 GPU 显存，默认 None 表示不设置。 |
| <code>memory_fraction</code> | <code>float \| None</code> | <code>None</code> | 可用的显存比例，默认 None 表示不设置。 |
| <code>allocator</code> | <code>JaxAllocator \| None</code> | <code>None</code> | 显存分配器，默认 None 表示不设置。 |
| <code>enable_x64</code> | <code>bool \| None</code> | <code>None</code> | 是否启用 64 位浮点，默认 None 表示不设置，沿用 JAX 的 float32 默认值或用户已有的进程设置。 |

> [!NOTE]
>
> 取值为 `None` 表示 FlyRuler 不触碰对应的环境变量，这对已经掌管设备策略的启动器与集群调度器很重要。普通 JAX 使用无需配置；只有需要 float64 时才显式设置 `enable_x64=True`，并在首次导入 JAX 前应用。

<a id="jaxruntimepolicy-platforms"></a>

#### `platforms`

```python
platforms: tuple[JaxPlatform, ...] | None = None
```

允许的 JAX 平台。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/jax_config.py:46`

<a id="jaxruntimepolicy-preallocate"></a>

#### `preallocate`

```python
preallocate: bool | None = None
```

是否预分配 GPU 显存。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/jax_config.py:48`

<a id="jaxruntimepolicy-memory_fraction"></a>

#### `memory_fraction`

```python
memory_fraction: float | None = None
```

可用的显存比例。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/jax_config.py:50`

<a id="jaxruntimepolicy-allocator"></a>

#### `allocator`

```python
allocator: JaxAllocator | None = None
```

显存分配器。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/jax_config.py:52`

<a id="jaxruntimepolicy-enable_x64"></a>

#### `enable_x64`

```python
enable_x64: bool | None = None
```

显式双精度开关；None 不修改进程配置，JAX 默认使用 float32。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/jax_config.py:54`

<a id="jaxruntimepolicy-__init__"></a>

#### `__init__`

```python
def __init__(platforms: tuple[JaxPlatform, ...] | None = None, preallocate: bool | None = None, memory_fraction: float | None = None, allocator: JaxAllocator | None = None, enable_x64: bool | None = None) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/jax_config.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/jax_config.py:28`

<a id="configure_jax_runtime"></a>

### `configure_jax_runtime`

```python
def configure_jax_runtime(policy: JaxRuntimePolicy) -> None
```

在当前进程导入 JAX 之前应用运行时策略。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>policy</code> | <code>JaxRuntimePolicy</code> | <code>—</code> | 要应用的 JAX 初始化选项。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>ValueError</code> | platforms 为空或重复、memory_fraction 不在 (0, 1]、 或者 allocator 与 preallocate、memory_fraction 同时设置。 |
| <code>RuntimeError</code> | 当前进程已经导入 JAX。 |

> [!NOTE]
>
> JAX 导入之后再修改设备或分配器不会生效，因此本函数在导入后直接报错，而不是假装配置成功。只有显式设置的字段会写入环境变量，其余由启动器掌控的设置保持不变。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/jax_config.py:58`
