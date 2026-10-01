# fly_ruler_core.api.resource_namespace

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

`fr.resource` 资源命名空间。

通过 `fr.resource` 声明外部资源。资源数据直接写入 Rust-owned SystemIR，CodeGen 从编译后的 plan 读取资源 payload 并固化进生成模块。

当前支持 `interpolator(name, grid_points, values, ...)` 查找表/插值器。

## 公开成员

| 名称                                      | 类型 | 定义位置 |
| ----------------------------------------- | ---- | -------- |
| [`ResourceNamespace`](#resourcenamespace) | 类   | 本页     |
| [`resource`](#resource)                   | 属性 | 本页     |

## 定义

<a id="resourcenamespace"></a>

### `ResourceNamespace`

```python
class ResourceNamespace
```

资源声明命名空间，通过 `fr.resource` 访问。

当前提供 `interpolator` 声明查找表/插值器，资源直接写入当前 SystemIR。

<a id="resourcenamespace-interpolator"></a>

#### `interpolator`

```python
def interpolator(name: str, grid_points: Any, values: Any, *, method: str = 'linear', n_out: int | None = None) -> PyResource
```

声明一个查找表/插值器资源。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>name</code> | <code>str</code> | <code>—</code> | 资源名称，必须在当前 SystemIR 范围内唯一。 |
| <code>grid_points</code> | <code>Any</code> | <code>—</code> | 每个维度的网格点列表，每项是至少含两个点的 1-D 数组。 |
| <code>values</code> | <code>Any</code> | <code>—</code> | 网格点对应的输出值数组，前导维度须与网格长度一致。 |
| <code>method</code> | <code>str</code> | <code>'linear'</code> | 插值方法，支持 <code>"linear"</code> 或 <code>"cubic"</code>，默认 <code>"linear"</code>。 |
| <code>n_out</code> | <code>int \| None</code> | <code>None</code> | 输出维度；省略时从 <code>values</code> 推断，默认 <code>None</code>。 |

**返回**

| 类型                    | 说明                         |
| ----------------------- | ---------------------------- |
| <code>PyResource</code> | 表示已声明插值器资源的对象。 |

**异常**

| 类型                    | 说明                                       |
| ----------------------- | ------------------------------------------ |
| <code>ValueError</code> | 方法不受支持、网格或取值形状不合法时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/resource_namespace.py:25`

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/resource_namespace.py:19`

<a id="resource"></a>

### `resource`

```python
resource = ResourceNamespace()
```

`fr.resource` 暴露的资源声明命名空间单例。

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/resource_namespace.py:126`
