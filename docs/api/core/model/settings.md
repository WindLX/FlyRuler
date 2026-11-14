# fly_ruler_core.model.settings

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

随模型保存的数值语义。

## 公开成员

| 名称                              | 类型 | 定义位置 |
| --------------------------------- | ---- | -------- |
| [`ModelSettings`](#modelsettings) | 类   | 本页     |

## 定义

<a id="modelsettings"></a>

### `ModelSettings`

```python
class ModelSettings(dt: float = 0.01, integrator: str = 'euler', so3_integrator: SO3Integrator = 'rkmk')
```

模型的数值语义；与后端、缓存和输出位置无关。

<a id="modelsettings-dt"></a>

#### `dt`

```python
dt: float = 0.01
```

离散化步长，单位秒，必须有限且大于零。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/settings.py:17`

<a id="modelsettings-integrator"></a>

#### `integrator`

```python
integrator: str = 'euler'
```

连续状态积分方法名称。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/settings.py:19`

<a id="modelsettings-so3_integrator"></a>

#### `so3_integrator`

```python
so3_integrator: SO3Integrator = 'rkmk'
```

SO(3)状态推进方式。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/settings.py:21`

<a id="modelsettings-__init__"></a>

#### `__init__`

```python
def __init__(dt: float = 0.01, integrator: str = 'euler', so3_integrator: SO3Integrator = 'rkmk') -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/settings.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/settings.py:13`
