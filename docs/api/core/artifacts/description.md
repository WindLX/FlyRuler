# fly_ruler_core.artifacts.description

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

产物与部署工程共用的完整 JSON 描述投影。

## 公开成员

| 名称                                              | 类型 | 定义位置 |
| ------------------------------------------------- | ---- | -------- |
| [`DeploymentDescription`](#deploymentdescription) | 类   | 本页     |

## 定义

<a id="deploymentdescription"></a>

### `DeploymentDescription`

```python
class DeploymentDescription(_Record)
```

无需加载执行后端即可读取的模型布局、初值、调用要求与实际交付入口。

<a id="deploymentdescription-model_program_version"></a>

#### `model_program_version`

```python
model_program_version: Literal[5]
```

部署描述所引用的模型程序格式。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/description.py:180`

<a id="deploymentdescription-name"></a>

#### `name`

```python
name: str
```

模型名称。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/description.py:182`

<a id="deploymentdescription-program_key"></a>

#### `program_key`

```python
program_key: str
```

完整模型身份。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/description.py:184`

<a id="deploymentdescription-plan_key"></a>

#### `plan_key`

```python
plan_key: str
```

编译计划身份。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/description.py:186`

<a id="deploymentdescription-settings"></a>

#### `settings`

```python
settings: _SavedSettings
```

模型步长（秒）、积分方法与 SO3 积分方式。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/description.py:188`

<a id="deploymentdescription-execution_order"></a>

#### `execution_order`

```python
execution_order: tuple[str, ...]
```

计划中的执行顺序。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/description.py:190`

<a id="deploymentdescription-spaces"></a>

#### `spaces`

```python
spaces: _Fields[_Space]
```

各变量空间的维度、路径、单位及扁平向量切片。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/description.py:192`

<a id="deploymentdescription-state_pairs"></a>

#### `state_pairs`

```python
state_pairs: tuple[StatePairInfo, ...]
```

状态存储坐标与切空间的配对。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/description.py:194`

<a id="deploymentdescription-analysis"></a>

#### `analysis`

```python
analysis: _Analysis
```

模型的逻辑表达式根和入口依赖。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/description.py:196`

<a id="deploymentdescription-defaults"></a>

#### `defaults`

```python
defaults: _Fields[_Fields[_Array]]
```

按空间和完整路径保存的显式默认值，保留数组维度。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/description.py:198`

<a id="deploymentdescription-initial_values"></a>

#### `initial_values`

```python
initial_values: _Fields[tuple[float, ...]]
```

x、xd、p 的完整扁平初始向量。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/description.py:200`

<a id="deploymentdescription-model_capabilities"></a>

#### `model_capabilities`

```python
model_capabilities: _Capabilities
```

模型的数学能力，与已经生成的入口区分。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/description.py:202`

<a id="deploymentdescription-requirements"></a>

#### `requirements`

```python
requirements: _Requirements
```

重新生成所需的计划调用与当前交付物运行所需的提供者和环境。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/description.py:204`

<a id="deploymentdescription-execution"></a>

#### `execution`

```python
execution: _Execution | None
```

实际入口及其 ABI；纯模型没有执行契约。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/description.py:206`

<a id="deploymentdescription-target"></a>

#### `target`

```python
target: _Target
```

实际目标、工程构建事实或纯模型的空目标段。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/description.py:208`

<a id="deploymentdescription-to_json"></a>

#### `to_json`

```python
def to_json() -> str
```

导出与工程 flyruler_model.json 相同的 JSON 字段，包括显式的 null。

**返回**

| 类型             | 说明                                                  |
| ---------------- | ----------------------------------------------------- |
| <code>str</code> | 可供 CLI、HTTP 或非 Python 消费者读取的 JSON 字符串。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/description.py:252`

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/description.py:177`
