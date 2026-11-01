# fly_ruler_core.artifacts

> 本页由 `fr-docs gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

已编译文件与生成运行时函数的公开描述。

编译器持有内存中的 `CompiledModel`，内部 artifact 存储持有持久化文件。 `Artifact` 是两者之间刻意保持很小的边界：它是一份清单及其依赖图的不可变、已验证快照。运行时与用户代码因此可以定位文件，而不必了解缓存目录布局，也不必自己解析 JSON。

Artifact 对象从不发布、修复或惰性发现文件。这些操作属于 `artifact_store`，使校验和验证与依赖环检测各自只有一份实现。

## 公开成员

| 名称                                          | 类型     | 定义位置 |
| --------------------------------------------- | -------- | -------- |
| [`read_topology`](#read_topology)             | 函数     | 本页     |
| [`ArtifactKind`](#artifactkind)               | 类型别名 | 本页     |
| [`ArtifactCachePolicy`](#artifactcachepolicy) | 类型别名 | 本页     |
| [`ArtifactFile`](#artifactfile)               | 类       | 本页     |
| [`Artifact`](#artifact)                       | 类       | 本页     |
| [`ArtifactInfo`](#artifactinfo)               | 类       | 本页     |
| [`CodegenProject`](#codegenproject)           | 类       | 本页     |

## 定义

<a id="read_topology"></a>

### `read_topology`

```python
def read_topology(path: str | Path) -> Mapping[str, object]
```

只读产物中的系统拓扑，不加载执行后端或数值资产。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>path</code> | <code>str \| Path</code> | <code>—</code> | 当前格式的产物目录或 manifest.json。 |

**返回**

| 类型                              | 说明                |
| --------------------------------- | ------------------- |
| <code>Mapping[str, object]</code> | 系统 IR JSON 对象。 |

**异常**

| 类型                           | 说明                                   |
| ------------------------------ | -------------------------------------- |
| <code>FileNotFoundError</code> | 清单或拓扑文件缺失。                   |
| <code>ValueError</code>        | 格式错误、拓扑歧义、依赖环或校验失败。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:248`

<a id="artifactkind"></a>

### `ArtifactKind`

```python
type ArtifactKind = Literal['system', 'plan', 'program', 'native', 'project', 'bundle']
```

artifact 种类字面量。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:24`

<a id="artifactcachepolicy"></a>

### `ArtifactCachePolicy`

```python
type ArtifactCachePolicy = Literal['reuse', 'rebuild', 'readonly', 'off']
```

缓存策略字面量。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:26`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:37`

<a id="artifactfile-assets"></a>

#### `ASSETS`

```python
ASSETS = 'assets'
```

外置载荷压缩包。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:39`

<a id="artifactfile-compiled_plan"></a>

#### `COMPILED_PLAN`

```python
COMPILED_PLAN = 'compiled_plan'
```

序列化后的编译计划。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:41`

<a id="artifactfile-plan_summary"></a>

#### `PLAN_SUMMARY`

```python
PLAN_SUMMARY = 'plan_summary'
```

计划摘要与维度信息。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:43`

<a id="artifactfile-backend_source"></a>

#### `BACKEND_SOURCE`

```python
BACKEND_SOURCE = 'backend_source'
```

生成的后端源码。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:45`

<a id="artifactfile-layout"></a>

#### `LAYOUT`

```python
LAYOUT = 'layout'
```

状态与输入布局说明。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:47`

<a id="artifactfile-casadi_function_graph"></a>

#### `CASADI_FUNCTION_GRAPH`

```python
CASADI_FUNCTION_GRAPH = 'casadi_function_graph'
```

统一序列化的 CasADi 入口集合，保留各入口之间的共享函数身份。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:49`

<a id="artifactfile-continuous_function"></a>

#### `CONTINUOUS_FUNCTION`

```python
CONTINUOUS_FUNCTION = 'continuous_function'
```

连续部分函数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:51`

<a id="artifactfile-discrete_function"></a>

#### `DISCRETE_FUNCTION`

```python
DISCRETE_FUNCTION = 'discrete_function'
```

离散部分函数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:53`

<a id="artifactfile-constrain_function"></a>

#### `CONSTRAIN_FUNCTION`

```python
CONSTRAIN_FUNCTION = 'constrain_function'
```

约束函数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:55`

<a id="artifactfile-observe_function"></a>

#### `OBSERVE_FUNCTION`

```python
OBSERVE_FUNCTION = 'observe_function'
```

纯观测 CasADi 函数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:57`

<a id="artifactfile-flow_function"></a>

#### `FLOW_FUNCTION`

```python
FLOW_FUNCTION = 'flow_function'
```

可变时长连续流函数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:59`

<a id="artifactfile-native_module"></a>

#### `NATIVE_MODULE`

```python
NATIVE_MODULE = 'native_module'
```

编译好的本地模块。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:61`

<a id="artifactfile-native_resource_description"></a>

#### `NATIVE_RESOURCE_DESCRIPTION`

```python
NATIVE_RESOURCE_DESCRIPTION = 'native_resource_description'
```

native只读资源布局、模式与ABI描述。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:63`

<a id="artifactfile-native_resources"></a>

#### `NATIVE_RESOURCES`

```python
NATIVE_RESOURCES = 'native_resources'
```

C++初始化读取的模型绑定NPZ。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:65`

<a id="artifactfile-native_resource_build"></a>

#### `NATIVE_RESOURCE_BUILD`

```python
NATIVE_RESOURCE_BUILD = 'native_resource_build'
```

资源adapter及二进制对象的可重建输入归档。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:67`

<a id="artifactfile-generated_c_source"></a>

#### `GENERATED_C_SOURCE`

```python
GENERATED_C_SOURCE = 'generated_c_source'
```

生成的 C 源码。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:69`

<a id="artifactfile-generated_c_units"></a>

#### `GENERATED_C_UNITS`

```python
GENERATED_C_UNITS = 'generated_c_units'
```

C 编译单元、内部头文件与依赖计划的可搬迁源码归档。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:71`

<a id="artifactfile-generated_c_header"></a>

#### `GENERATED_C_HEADER`

```python
GENERATED_C_HEADER = 'generated_c_header'
```

生成的 C 头文件。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:73`

<a id="artifactfile-wrapper_source"></a>

#### `WRAPPER_SOURCE`

```python
WRAPPER_SOURCE = 'wrapper_source'
```

本地模块包装源码。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:75`

<a id="artifactfile-cmake_project"></a>

#### `CMAKE_PROJECT`

```python
CMAKE_PROJECT = 'cmake_project'
```

CMake 工程文件。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:77`

<a id="artifactfile-model_info"></a>

#### `MODEL_INFO`

```python
MODEL_INFO = 'model_info'
```

模型元信息。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:79`

<a id="artifactfile-readme"></a>

#### `README`

```python
README = 'readme'
```

产物说明文档。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:81`

<a id="artifactfile-configure_log"></a>

#### `CONFIGURE_LOG`

```python
CONFIGURE_LOG = 'configure_log'
```

配置阶段日志。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:83`

<a id="artifactfile-build_log"></a>

#### `BUILD_LOG`

```python
BUILD_LOG = 'build_log'
```

构建阶段日志。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:85`

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:34`

<a id="artifact"></a>

### `Artifact`

```python
class Artifact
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

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:109`

<a id="artifact-key"></a>

#### `key`

```python
key: str
```

artifact 内容键。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:111`

<a id="artifact-path"></a>

#### `path`

```python
path: Path
```

artifact 目录。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:113`

<a id="artifact-cache_hit"></a>

#### `cache_hit`

```python
cache_hit: bool
```

是否来自缓存命中。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:115`

<a id="artifact-files"></a>

#### `files`

```python
files: Mapping[ArtifactFile, Path]
```

文件角色到路径的映射。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:117`

<a id="artifact-dependencies"></a>

#### `dependencies`

```python
dependencies: Mapping[str, Artifact]
```

依赖名到 artifact 的映射。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:119`

<a id="artifact-metadata"></a>

#### `metadata`

```python
metadata: Mapping[str, object]
```

该 artifact 的元数据。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:121`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:132`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:140`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:159`

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:89`

<a id="artifactinfo"></a>

### `ArtifactInfo`

```python
class ArtifactInfo
```

可读的 artifact 索引信息。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>artifact</code> | <code>Artifact</code> | <code>—</code> | 已验证的清单及依赖视图。 |
| <code>name</code> | <code>str</code> | <code>—</code> | 模型或工程名称。 |
| <code>backend</code> | <code>str \| None</code> | <code>—</code> | 后端名称；不适用时为 <code>None</code>。 |
| <code>target</code> | <code>str \| None</code> | <code>—</code> | 目标名称；不适用时为 <code>None</code>。 |
| <code>batch_size</code> | <code>int \| None</code> | <code>—</code> | 批量大小；非批量目标为 <code>None</code>。 |
| <code>settings</code> | <code>NumericalSettings \| None</code> | <code>—</code> | 数值设置；artifact 未携带时为 <code>None</code>。 |

<a id="artifactinfo-artifact"></a>

#### `artifact`

```python
artifact: Artifact
```

已验证的清单及依赖视图。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:210`

<a id="artifactinfo-name"></a>

#### `name`

```python
name: str
```

模型或工程名称。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:212`

<a id="artifactinfo-backend"></a>

#### `backend`

```python
backend: str | None
```

后端名称；不适用时为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:214`

<a id="artifactinfo-target"></a>

#### `target`

```python
target: str | None
```

目标名称；不适用时为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:216`

<a id="artifactinfo-batch_size"></a>

#### `batch_size`

```python
batch_size: int | None
```

批量大小；非批量目标为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:218`

<a id="artifactinfo-settings"></a>

#### `settings`

```python
settings: NumericalSettings | None
```

数值设置；artifact 未携带时为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:220`

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:197`

<a id="codegenproject"></a>

### `CodegenProject`

```python
class CodegenProject
```

导出的 C++ 或 PX4 工程及构建提示。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>output_dir</code> | <code>Path</code> | <code>—</code> | 已生成工程的目录。 |
| <code>target</code> | <code>Literal['cpp_project', 'px4_module']</code> | <code>—</code> | 工程目标类型。 |
| <code>artifact</code> | <code>Artifact \| None</code> | <code>—</code> | 持久化工程 artifact；缓存关闭时为 <code>None</code>。 |
| <code>build_hint</code> | <code>str</code> | <code>—</code> | 构建该工程的命令提示。 |
| <code>compilation_report</code> | <code>CompilationReport</code> | <code>—</code> | 生成过程的编译报告。 |

<a id="codegenproject-output_dir"></a>

#### `output_dir`

```python
output_dir: Path
```

已生成工程的目录。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:236`

<a id="codegenproject-target"></a>

#### `target`

```python
target: Literal['cpp_project', 'px4_module']
```

工程目标类型。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:238`

<a id="codegenproject-artifact"></a>

#### `artifact`

```python
artifact: Artifact | None
```

持久化工程 artifact；缓存关闭时为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:240`

<a id="codegenproject-build_hint"></a>

#### `build_hint`

```python
build_hint: str
```

构建该工程的命令提示。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:242`

<a id="codegenproject-compilation_report"></a>

#### `compilation_report`

```python
compilation_report: CompilationReport
```

生成过程的编译报告。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:244`

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:224`
