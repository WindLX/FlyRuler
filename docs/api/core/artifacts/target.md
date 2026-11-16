# fly_ruler_core.artifacts.target

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

定义与运行工厂分离的确定目标事实。

## 公开成员

| 名称                                      | 类型 | 定义位置 |
| ----------------------------------------- | ---- | -------- |
| [`TargetKind`](#targetkind)               | 类   | 本页     |
| [`TargetDescription`](#targetdescription) | 类   | 本页     |
| [`TargetProgram`](#targetprogram)         | 类   | 本页     |
| [`EntryContract`](#entrycontract)         | 类   | 本页     |
| [`ArgumentContract`](#argumentcontract)   | 类   | 本页     |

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/target.py:35`

<a id="targetkind-native"></a>

#### `NATIVE`

```python
NATIVE = 'native'
```

由标量 native 扩展运行。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/target.py:37`

<a id="targetkind-native_batch"></a>

#### `NATIVE_BATCH`

```python
NATIVE_BATCH = 'native_batch'
```

由固定批量大小的 native 扩展运行。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/target.py:39`

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/target.py:32`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/target.py:83`

<a id="targetdescription-backend"></a>

#### `backend`

```python
backend: str
```

生成函数所用的数组 backend 名称。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/target.py:85`

<a id="targetdescription-key"></a>

#### `key`

```python
key: str
```

确定目标 artifact 的语义内容键。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/target.py:87`

<a id="targetdescription-optimization"></a>

#### `optimization`

```python
optimization: OptimizationReport
```

生成时固定的逐入口裁切事实。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/target.py:89`

<a id="targetdescription-batch_size"></a>

#### `batch_size`

```python
batch_size: int | None = None
```

批量目标的固定大小；非批量目标为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/target.py:91`

<a id="targetdescription-backend_options"></a>

#### `backend_options`

```python
backend_options: Mapping[str, str] = field(default_factory=dict)
```

已确定的后端数值选项。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/target.py:94`

<a id="targetdescription-native_options"></a>

#### `native_options`

```python
native_options: Mapping[str, str | int | None] = field(default_factory=dict)
```

native 的构建类型、资源模式、线程等目标设置。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/target.py:96`

<a id="targetdescription-abi"></a>

#### `abi`

```python
abi: Mapping[str, str] = field(default_factory=dict)
```

保存的运行平台、机器架构与 Python ABI 要求。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/target.py:98`

<a id="targetdescription-entries"></a>

#### `entries`

```python
entries: Mapping[str, EntryContract] = field(default_factory=dict)
```

五类实际入口的不可变执行契约。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/target.py:100`

<a id="targetdescription-block_decisions"></a>

#### `block_decisions`

```python
block_decisions: tuple[BlockRepresentation, ...] = ()
```

实际生成的 Block 决策，包括被裁切项；不包含操作耗时。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/target.py:102`

<a id="targetdescription-observe_available"></a>

#### `observe_available`

```python
observe_available: bool
```

从实际入口契约读取观测能力，不另存一份能力真相。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/target.py:106`

<a id="targetdescription-prune_unused"></a>

#### `prune_unused`

```python
prune_unused: bool
```

返回生成时的全局裁切选择。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/target.py:111`

<a id="targetdescription-block_modes"></a>

#### `block_modes`

```python
block_modes: Mapping[str, Literal['mx', 'sx']]
```

从完整决策投影实际参与执行的 Block 表示。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/target.py:116`

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/target.py:79`

<a id="targetprogram"></a>

### `TargetProgram`

```python
class TargetProgram
```

将模型程序与确定目标的生成文件闭包关联。

<a id="targetprogram-program"></a>

#### `program`

```python
program: ModelProgram
```

生成此目标的后端无关模型程序。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/target.py:147`

<a id="targetprogram-artifact"></a>

#### `artifact`

```python
artifact: Artifact
```

包含生成文件完整闭包的不可变产物视图。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/target.py:149`

<a id="targetprogram-description"></a>

#### `description`

```python
description: TargetDescription
```

生成或恢复阶段提供的目标事实。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/target.py:151`

<a id="targetprogram-compilation_report"></a>

#### `compilation_report`

```python
compilation_report: CompilationReport | None = None
```

生成过程报告；从路径恢复时可为空。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/target.py:153`

<a id="targetprogram-path"></a>

#### `path`

```python
path: Path
```

返回闭合目标产物目录。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/target.py:157`

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/target.py:143`

<a id="entrycontract"></a>

### `EntryContract`

```python
class EntryContract
```

一个已生成入口的规范调用事实，不包含可调用对象。

<a id="entrycontract-available"></a>

#### `available`

```python
available: bool
```

生成器是否实际交付此入口。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/target.py:65`

<a id="entrycontract-arguments"></a>

#### `arguments`

```python
arguments: tuple[ArgumentContract, ...]
```

按调用顺序排列的输入。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/target.py:67`

<a id="entrycontract-results"></a>

#### `results`

```python
results: tuple[ArgumentContract, ...]
```

按返回顺序排列的输出。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/target.py:69`

<a id="entrycontract-time_semantics"></a>

#### `time_semantics`

```python
time_semantics: str
```

时间、固定步长、输出采样时刻和离散状态更新规则。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/target.py:71`

<a id="entrycontract-symbol"></a>

#### `symbol`

```python
symbol: str
```

运行适配层暴露的入口名称；源码工程为 C++ 方法名。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/target.py:73`

<a id="entrycontract-duration_constraint"></a>

#### `duration_constraint`

```python
duration_constraint: Literal['nonnegative', 'none'] = 'none'
```

flow 数值持续时长必须有限且非负；符号/JIT 以此为定义域。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/target.py:75`

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/target.py:61`

<a id="argumentcontract"></a>

### `ArgumentContract`

```python
class ArgumentContract
```

规范调用边界上的一个参数或结果；变量布局由 space 引用，不另存变量清单。

<a id="argumentcontract-name"></a>

#### `name`

```python
name: str
```

调用参数名或结果字段名。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/target.py:47`

<a id="argumentcontract-space"></a>

#### `space`

```python
space: str | None
```

ModelLayout.spaces 中的键；时间参数为 None。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/target.py:49`

<a id="argumentcontract-shape"></a>

#### `shape`

```python
shape: tuple[int, ...]
```

规范数组形状；时间标量为 ()，批量变量为 (B, N)。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/target.py:51`

<a id="argumentcontract-shared_shape"></a>

#### `shared_shape`

```python
shared_shape: tuple[int, ...] | None = None
```

允许的共享输入形状；无共享广播时为 None。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/target.py:53`

<a id="argumentcontract-dtype"></a>

#### `dtype`

```python
dtype: str = 'float64'
```

数值类型；JAX 使用运行环境配置的浮点精度。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/target.py:55`

<a id="argumentcontract-unit"></a>

#### `unit`

```python
unit: str | None = None
```

时间为 s，混合物理量向量的单位由变量布局给出。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/target.py:57`

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/target.py:43`
