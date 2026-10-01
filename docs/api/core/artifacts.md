# fly_ruler_core.artifacts

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

已编译文件与生成运行时函数的公开描述。

编译器持有内存中的 `CompiledModel`，内部 artifact 存储持有持久化文件。 `Artifact` 是两者之间刻意保持很小的边界：它是一份清单及其依赖图的不可变、已验证快照。运行时与用户代码因此可以定位文件，而不必了解缓存目录布局，也不必自己解析 JSON。

Artifact 对象从不发布、修复或惰性发现文件。这些操作属于 `artifact_store`，使校验和验证与依赖环检测各自只有一份实现。

## 公开成员

| 名称                                          | 类型     | 定义位置 |
| --------------------------------------------- | -------- | -------- |
| [`ArrayT`](#arrayt)                           | 属性     | 本页     |
| [`ArrayCovT`](#arraycovt)                     | 属性     | 本页     |
| [`ArtifactKind`](#artifactkind)               | 类型别名 | 本页     |
| [`ArtifactCachePolicy`](#artifactcachepolicy) | 类型别名 | 本页     |
| [`ArtifactFile`](#artifactfile)               | 类       | 本页     |
| [`Artifact`](#artifact)                       | 类       | 本页     |
| [`StepFn`](#stepfn)                           | 类       | 本页     |
| [`DiscreteFn`](#discretefn)                   | 类       | 本页     |
| [`ConstrainFn`](#constrainfn)                 | 类       | 本页     |
| [`DefaultPFn`](#defaultpfn)                   | 类       | 本页     |
| [`ResourceSpec`](#resourcespec)               | 类       | 本页     |
| [`ResourceMap`](#resourcemap)                 | 类型别名 | 本页     |
| [`GeneratedModule`](#generatedmodule)         | 类       | 本页     |

## 定义

<a id="arrayt"></a>

### `ArrayT`

```python
ArrayT = TypeVar('ArrayT')
```

后端数组类型变量。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:29`

<a id="arraycovt"></a>

### `ArrayCovT`

```python
ArrayCovT = TypeVar('ArrayCovT', covariant=True)
```

协变的后端数组类型变量。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:31`

<a id="artifactkind"></a>

### `ArtifactKind`

```python
type ArtifactKind = Literal['system', 'plan', 'backend', 'native', 'project']
```

artifact 种类字面量。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:33`

<a id="artifactcachepolicy"></a>

### `ArtifactCachePolicy`

```python
type ArtifactCachePolicy = Literal['reuse', 'rebuild', 'readonly', 'off']
```

缓存策略字面量。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:35`

<a id="artifactfile"></a>

### `ArtifactFile`

```python
class ArtifactFile(StrEnum)
```

artifact 存储发布文件的稳定角色。

<a id="artifactfile-system_ir"></a>

#### `SYSTEM_IR`

```python
SYSTEM_IR = 'system_ir'
```

系统 IR 定义。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:45`

<a id="artifactfile-assets"></a>

#### `ASSETS`

```python
ASSETS = 'assets'
```

外置载荷压缩包。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:47`

<a id="artifactfile-compiled_plan"></a>

#### `COMPILED_PLAN`

```python
COMPILED_PLAN = 'compiled_plan'
```

序列化后的编译计划。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:49`

<a id="artifactfile-plan_summary"></a>

#### `PLAN_SUMMARY`

```python
PLAN_SUMMARY = 'plan_summary'
```

计划摘要与维度信息。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:51`

<a id="artifactfile-backend_source"></a>

#### `BACKEND_SOURCE`

```python
BACKEND_SOURCE = 'backend_source'
```

生成的后端源码。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:53`

<a id="artifactfile-layout"></a>

#### `LAYOUT`

```python
LAYOUT = 'layout'
```

状态与输入布局说明。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:55`

<a id="artifactfile-continuous_function"></a>

#### `CONTINUOUS_FUNCTION`

```python
CONTINUOUS_FUNCTION = 'continuous_function'
```

连续部分函数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:57`

<a id="artifactfile-discrete_function"></a>

#### `DISCRETE_FUNCTION`

```python
DISCRETE_FUNCTION = 'discrete_function'
```

离散部分函数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:59`

<a id="artifactfile-constrain_function"></a>

#### `CONSTRAIN_FUNCTION`

```python
CONSTRAIN_FUNCTION = 'constrain_function'
```

约束函数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:61`

<a id="artifactfile-native_module"></a>

#### `NATIVE_MODULE`

```python
NATIVE_MODULE = 'native_module'
```

编译好的本地模块。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:63`

<a id="artifactfile-generated_c_source"></a>

#### `GENERATED_C_SOURCE`

```python
GENERATED_C_SOURCE = 'generated_c_source'
```

生成的 C 源码。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:65`

<a id="artifactfile-generated_c_header"></a>

#### `GENERATED_C_HEADER`

```python
GENERATED_C_HEADER = 'generated_c_header'
```

生成的 C 头文件。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:67`

<a id="artifactfile-wrapper_source"></a>

#### `WRAPPER_SOURCE`

```python
WRAPPER_SOURCE = 'wrapper_source'
```

本地模块包装源码。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:69`

<a id="artifactfile-cmake_project"></a>

#### `CMAKE_PROJECT`

```python
CMAKE_PROJECT = 'cmake_project'
```

CMake 工程文件。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:71`

<a id="artifactfile-model_info"></a>

#### `MODEL_INFO`

```python
MODEL_INFO = 'model_info'
```

模型元信息。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:73`

<a id="artifactfile-readme"></a>

#### `README`

```python
README = 'readme'
```

产物说明文档。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:75`

<a id="artifactfile-configure_log"></a>

#### `CONFIGURE_LOG`

```python
CONFIGURE_LOG = 'configure_log'
```

配置阶段日志。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:77`

<a id="artifactfile-build_log"></a>

#### `BUILD_LOG`

```python
BUILD_LOG = 'build_log'
```

构建阶段日志。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:79`

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:42`

<a id="artifact"></a>

### `Artifact`

```python
class Artifact(kind: ArtifactKind, key: str, path: Path, cache_hit: bool, files: Mapping[ArtifactFile, Path], dependencies: Mapping[str, Artifact], metadata: Mapping[str, object])
```

已验证清单及其全部依赖的不可变视图。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>kind</code> | <code>ArtifactKind</code> | <code>—</code> | artifact 种类。 |
| <code>key</code> | <code>str</code> | <code>—</code> | artifact 内容键。 |
| <code>path</code> | <code>Path</code> | <code>—</code> | artifact 目录。 |
| <code>cache_hit</code> | <code>bool</code> | <code>—</code> | 是否来自缓存命中。 |
| <code>files</code> | <code>Mapping[ArtifactFile, Path]</code> | <code>—</code> | 文件角色到路径的映射。 |
| <code>dependencies</code> | <code>Mapping[str, Artifact]</code> | <code>—</code> | 依赖名到 artifact 的映射。 |
| <code>metadata</code> | <code>Mapping[str, object]</code> | <code>—</code> | 该 artifact 的元数据。 |

> [!NOTE]
>
> `files` 是本 artifact 与其依赖暴露文件的并集。存储在加载时拒绝重复角色，因此即使在后端或本地 artifact 上调用 `file(ArtifactFile.COMPILED_PLAN)` 也没有歧义。`dependencies` 保留具名图，供需要来源而不是文件的调用方使用。

<a id="artifact-kind"></a>

#### `kind`

```python
kind: ArtifactKind
```

artifact 种类。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:103`

<a id="artifact-key"></a>

#### `key`

```python
key: str
```

artifact 内容键。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:105`

<a id="artifact-path"></a>

#### `path`

```python
path: Path
```

artifact 目录。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:107`

<a id="artifact-cache_hit"></a>

#### `cache_hit`

```python
cache_hit: bool
```

是否来自缓存命中。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:109`

<a id="artifact-files"></a>

#### `files`

```python
files: Mapping[ArtifactFile, Path]
```

文件角色到路径的映射。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:111`

<a id="artifact-dependencies"></a>

#### `dependencies`

```python
dependencies: Mapping[str, Artifact]
```

依赖名到 artifact 的映射。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:113`

<a id="artifact-metadata"></a>

#### `metadata`

```python
metadata: Mapping[str, object]
```

该 artifact 的元数据。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:115`

<a id="artifact-manifest_path"></a>

#### `manifest_path`

```python
manifest_path: Path
```

返回生成该描述的清单路径。

**返回**

| 类型              | 说明                                           |
| ----------------- | ---------------------------------------------- |
| <code>Path</code> | artifact 目录下的 <code>manifest.json</code>。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:126`

<a id="artifact-file"></a>

#### `file`

```python
def file(role: ArtifactFile) -> Path
```

返回依赖图中该角色对应的唯一文件。

**参数**

| 名称              | 类型                      | 默认值         | 说明       |
| ----------------- | ------------------------- | -------------- | ---------- |
| <code>role</code> | <code>ArtifactFile</code> | <code>—</code> | 文件角色。 |

**返回**

| 类型              | 说明                   |
| ----------------- | ---------------------- |
| <code>Path</code> | 该角色对应的文件路径。 |

**异常**

| 类型                  | 说明                       |
| --------------------- | -------------------------- |
| <code>KeyError</code> | 依赖图中不存在该文件角色。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:134`

<a id="artifact-dependency"></a>

#### `dependency`

```python
def dependency(kind: str) -> Artifact
```

返回指定种类的唯一直接或传递依赖。

**参数**

| 名称              | 类型             | 默认值         | 说明                 |
| ----------------- | ---------------- | -------------- | -------------------- |
| <code>kind</code> | <code>str</code> | <code>—</code> | 目标 artifact 种类。 |

**返回**

| 类型                  | 说明                  |
| --------------------- | --------------------- |
| <code>Artifact</code> | 匹配的依赖 artifact。 |

**异常**

| 类型                    | 说明                                     |
| ----------------------- | ---------------------------------------- |
| <code>KeyError</code>   | 依赖图中不存在该种类。                   |
| <code>ValueError</code> | 该种类的依赖多于一个，无法确定唯一结果。 |

> [!NOTE]
>
> 清单里的依赖名描述边（例如 `backend`），而 `Artifact.kind` 描述节点。按节点种类查询，使中间 artifact 新增不同名的边时公开查询保持稳定。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:153`

<a id="artifact-__init__"></a>

#### `__init__`

```python
def __init__(kind: ArtifactKind, key: str, path: Path, cache_hit: bool, files: Mapping[ArtifactFile, Path], dependencies: Mapping[str, Artifact], metadata: Mapping[str, object]) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:83`

<a id="stepfn"></a>

### `StepFn`

```python
class StepFn(Protocol[ArrayT])
```

生成单步函数协议，含公开关键字名。

**运算符**

| 运算符          | 方法                  | 说明                 |
| --------------- | --------------------- | -------------------- |
| <code>()</code> | <code>**call**</code> | 推进一个连续时间步。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:191`

<a id="discretefn"></a>

### `DiscreteFn`

```python
class DiscreteFn(Protocol[ArrayT])
```

生成单步离散函数协议，含公开关键字名。

**运算符**

| 运算符          | 方法                  | 说明                 |
| --------------- | --------------------- | -------------------- |
| <code>()</code> | <code>**call**</code> | 推进一个离散时间步。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:217`

<a id="constrainfn"></a>

### `ConstrainFn`

```python
class ConstrainFn(Protocol[ArrayT])
```

生成约束函数协议，含公开关键字名。

**运算符**

| 运算符          | 方法                  | 说明                   |
| --------------- | --------------------- | ---------------------- |
| <code>()</code> | <code>**call**</code> | 计算带约束的连续状态。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:243`

<a id="defaultpfn"></a>

### `DefaultPFn`

```python
class DefaultPFn(Protocol[ArrayCovT])
```

生成默认参数函数协议，含公开关键字名。

**运算符**

| 运算符          | 方法                  | 说明               |
| --------------- | --------------------- | ------------------ |
| <code>()</code> | <code>**call**</code> | 返回参数的默认值。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:269`

<a id="resourcespec"></a>

### `ResourceSpec`

```python
class ResourceSpec(TypedDict)
```

与 Rust IR 并行携带的 Python 侧资源数据。

> [!NOTE]
>
> Rust 只存储 `path`、`name` 与 `kind` 元数据；完整的查表数据保存在这里，并由代码生成烘焙进生成代码。

<a id="resourcespec-kind"></a>

#### `kind`

```python
kind: str
```

资源种类。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:289`

<a id="resourcespec-path"></a>

#### `path`

```python
path: str
```

资源路径。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:291`

<a id="resourcespec-name"></a>

#### `name`

```python
name: str
```

资源名称。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:293`

<a id="resourcespec-grid_points"></a>

#### `grid_points`

```python
grid_points: list[Any]
```

查表网格点。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:295`

<a id="resourcespec-values"></a>

#### `values`

```python
values: Any
```

查表数据。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:297`

<a id="resourcespec-method"></a>

#### `method`

```python
method: str
```

插值方法。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:299`

<a id="resourcespec-n_out"></a>

#### `n_out`

```python
n_out: int
```

输出数量。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:301`

<a id="resourcespec-output_shape"></a>

#### `output_shape`

```python
output_shape: tuple[int, ...]
```

输出形状。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:303`

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:281`

<a id="resourcemap"></a>

### `ResourceMap`

```python
type ResourceMap = dict[str, ResourceSpec]
```

资源名到资源数据的映射。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:307`

<a id="generatedmodule"></a>

### `GeneratedModule`

```python
class GeneratedModule(source_code: str, continuous_fn: StepFn[ArrayT], discrete_fn: DiscreteFn[ArrayT] | None = None, constrain_fn: ConstrainFn[ArrayT] | None = None, default_p_fn: DefaultPFn[ArrayT] | None = None, n_x: int = 0, n_xdot: int = 0, n_xd: int = 0, n_p: int = 0, n_u: int = 0, n_y: int = 0, n_e: int = 0)
```

代码生成函数与元数据的容器。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>source_code</code> | <code>str</code> | <code>—</code> | 生成的后端源码。 |
| <code>continuous_fn</code> | <code>StepFn[ArrayT]</code> | <code>—</code> | 连续部分单步函数。 |
| <code>discrete_fn</code> | <code>DiscreteFn[ArrayT] \| None</code> | <code>None</code> | 离散部分单步函数，默认 None。 |
| <code>constrain_fn</code> | <code>ConstrainFn[ArrayT] \| None</code> | <code>None</code> | 约束函数，默认 None。 |
| <code>default_p_fn</code> | <code>DefaultPFn[ArrayT] \| None</code> | <code>None</code> | 默认参数函数，默认 None。 |
| <code>n_x</code> | <code>int</code> | <code>0</code> | 连续状态维度，默认 0。 |
| <code>n_xdot</code> | <code>int</code> | <code>0</code> | 状态导数维度，默认 0。 |
| <code>n_xd</code> | <code>int</code> | <code>0</code> | 离散状态维度，默认 0。 |
| <code>n_p</code> | <code>int</code> | <code>0</code> | 参数维度，默认 0。 |
| <code>n_u</code> | <code>int</code> | <code>0</code> | 输入维度，默认 0。 |
| <code>n_y</code> | <code>int</code> | <code>0</code> | 输出维度，默认 0。 |
| <code>n_e</code> | <code>int</code> | <code>0</code> | 效应维度，默认 0。 |

<a id="generatedmodule-source_code"></a>

#### `source_code`

```python
source_code: str
```

生成的后端源码。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:330`

<a id="generatedmodule-continuous_fn"></a>

#### `continuous_fn`

```python
continuous_fn: StepFn[ArrayT]
```

连续部分单步函数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:332`

<a id="generatedmodule-discrete_fn"></a>

#### `discrete_fn`

```python
discrete_fn: DiscreteFn[ArrayT] | None = None
```

离散部分单步函数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:334`

<a id="generatedmodule-constrain_fn"></a>

#### `constrain_fn`

```python
constrain_fn: ConstrainFn[ArrayT] | None = None
```

约束函数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:336`

<a id="generatedmodule-default_p_fn"></a>

#### `default_p_fn`

```python
default_p_fn: DefaultPFn[ArrayT] | None = None
```

默认参数函数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:338`

<a id="generatedmodule-n_x"></a>

#### `n_x`

```python
n_x: int = 0
```

连续状态维度。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:341`

<a id="generatedmodule-n_xdot"></a>

#### `n_xdot`

```python
n_xdot: int = 0
```

状态导数维度。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:343`

<a id="generatedmodule-n_xd"></a>

#### `n_xd`

```python
n_xd: int = 0
```

离散状态维度。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:345`

<a id="generatedmodule-n_p"></a>

#### `n_p`

```python
n_p: int = 0
```

参数维度。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:347`

<a id="generatedmodule-n_u"></a>

#### `n_u`

```python
n_u: int = 0
```

输入维度。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:349`

<a id="generatedmodule-n_y"></a>

#### `n_y`

```python
n_y: int = 0
```

输出维度。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:351`

<a id="generatedmodule-n_e"></a>

#### `n_e`

```python
n_e: int = 0
```

效应维度。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:353`

<a id="generatedmodule-__init__"></a>

#### `__init__`

```python
def __init__(source_code: str, continuous_fn: StepFn[ArrayT], discrete_fn: DiscreteFn[ArrayT] | None = None, constrain_fn: ConstrainFn[ArrayT] | None = None, default_p_fn: DefaultPFn[ArrayT] | None = None, n_x: int = 0, n_xdot: int = 0, n_xd: int = 0, n_p: int = 0, n_u: int = 0, n_y: int = 0, n_e: int = 0) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts.py:311`
