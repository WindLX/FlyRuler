# fly_ruler_core.model.target

> 本页由 `fr-docs gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

定义与运行工厂分离的确定目标事实。

## 公开成员

| 名称                                      | 类型 | 定义位置 |
| ----------------------------------------- | ---- | -------- |
| [`TargetKind`](#targetkind)               | 类   | 本页     |
| [`TargetDescription`](#targetdescription) | 类   | 本页     |

## 定义

<a id="targetkind"></a>

### `TargetKind`

```python
class TargetKind(StrEnum)
```

模型产物使用的运行目标类别。

<a id="targetkind-python"></a>

#### `PYTHON`

```python
PYTHON = 'python'
```

由 Python 后端运行。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/target.py:14`

<a id="targetkind-native"></a>

#### `NATIVE`

```python
NATIVE = 'native'
```

由标量 native 扩展运行。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/target.py:16`

<a id="targetkind-native_batch"></a>

#### `NATIVE_BATCH`

```python
NATIVE_BATCH = 'native_batch'
```

由固定批量大小的 native 扩展运行。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/target.py:18`

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/target.py:11`

<a id="targetdescription"></a>

### `TargetDescription`

```python
class TargetDescription
```

记录编译模型的目标、后端和可选缓存身份。

<a id="targetdescription-kind"></a>

#### `kind`

```python
kind: TargetKind
```

运行目标类别。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/target.py:26`

<a id="targetdescription-backend"></a>

#### `backend`

```python
backend: str
```

生成函数所用的数组 backend 名称。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/target.py:28`

<a id="targetdescription-key"></a>

#### `key`

```python
key: str
```

确定目标 artifact 的语义内容键。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/target.py:30`

<a id="targetdescription-batch_size"></a>

#### `batch_size`

```python
batch_size: int | None = None
```

批量目标的固定大小；非批量目标为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/target.py:32`

<a id="targetdescription-backend_options"></a>

#### `backend_options`

```python
backend_options: Mapping[str, str] = field(default_factory=dict)
```

已确定的后端数值选项。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/target.py:35`

<a id="targetdescription-native_options"></a>

#### `native_options`

```python
native_options: Mapping[str, str | int | None] = field(default_factory=dict)
```

native 的构建类型、资源模式、线程等目标设置。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/target.py:37`

<a id="targetdescription-abi"></a>

#### `abi`

```python
abi: Mapping[str, str] = field(default_factory=dict)
```

保存的运行平台、机器架构与 Python ABI 要求。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/target.py:39`

<a id="targetdescription-observe_available"></a>

#### `observe_available`

```python
observe_available: bool = True
```

该目标是否提供当前输出观测入口。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/target.py:41`

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/target.py:22`
