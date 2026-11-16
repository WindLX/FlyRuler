# fly_ruler_core.artifacts

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

模型程序、生成目标与源码工程的文件闭包入口。

产物层统一角色、描述、文件完整性、闭包保存与发布。编译器返回模型或目标程序，执行实例由 runtime.bind 独立创建。open 提供轻量只读视图；read_program 和 read_target/read_project 恢复阶段事实；save 交付可搬迁的完整闭包。

## 公开成员

| 名称 | 类型 | 定义位置 |
| --- | --- | --- |
| [`SourceProject`](project.md#sourceproject) | 类 | [fly_ruler_core.artifacts.project](project.md) |
| [`ProjectDescription`](project.md#projectdescription) | 类 | [fly_ruler_core.artifacts.project](project.md) |
| [`read_project`](#read_project) | 函数 | 本页 |
| [`BlockRepresentation`](generation.md#blockrepresentation) | 类 | [fly_ruler_core.artifacts.generation](generation.md) |
| [`EntryOptimization`](optimization.md#entryoptimization) | 类 | [fly_ruler_core.artifacts.optimization](optimization.md) |
| [`OptimizationReport`](optimization.md#optimizationreport) | 类 | [fly_ruler_core.artifacts.optimization](optimization.md) |
| [`TargetProgram`](target.md#targetprogram) | 类 | [fly_ruler_core.artifacts.target](target.md) |
| [`TargetDescription`](target.md#targetdescription) | 类 | [fly_ruler_core.artifacts.target](target.md) |
| [`TargetKind`](target.md#targetkind) | 类 | [fly_ruler_core.artifacts.target](target.md) |
| [`ArgumentContract`](target.md#argumentcontract) | 类 | [fly_ruler_core.artifacts.target](target.md) |
| [`EntryContract`](target.md#entrycontract) | 类 | [fly_ruler_core.artifacts.target](target.md) |
| [`Artifact`](#artifact) | 类 | 本页 |
| [`ArtifactKind`](#artifactkind) | 类型别名 | 本页 |
| [`ArtifactCachePolicy`](#artifactcachepolicy) | 类型别名 | 本页 |
| [`open`](#open) | 函数 | 本页 |
| [`read_program`](#read_program) | 函数 | 本页 |
| [`read_target`](#read_target) | 函数 | 本页 |
| [`save`](#save) | 函数 | 本页 |
| [`ArtifactReader`](reader.md#artifactreader) | 类 | [fly_ruler_core.artifacts.reader](reader.md) |
| [`ArtifactFile`](#artifactfile) | 类 | 本页 |

## 定义

<a id="read_project"></a>

### `read_project`

```python
def read_project(path: str | Path) -> SourceProject
```

恢复源码工程及其模型事实，不导入原提供者、不重新生成或构建。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>path</code> | <code>str \| Path</code> | <code>—</code> | 工程目录或 manifest.json 路径。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>SourceProject</code> | 校验通过的 SourceProject，路径与构建提示对应当前目录。 |

**异常**

| 类型                           | 说明                                   |
| ------------------------------ | -------------------------------------- |
| <code>ValueError</code>        | 类型、版本、工程事实或文件闭包不一致。 |
| <code>FileNotFoundError</code> | 库存声明的文件缺失。                   |

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:105`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:114`

<a id="artifact-key"></a>

#### `key`

```python
key: str
```

artifact 内容键。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:116`

<a id="artifact-path"></a>

#### `path`

```python
path: Path
```

artifact 目录。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:118`

<a id="artifact-cache_hit"></a>

#### `cache_hit`

```python
cache_hit: bool
```

是否来自缓存命中。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:120`

<a id="artifact-files"></a>

#### `files`

```python
files: Mapping[ArtifactFile, Path]
```

文件角色到路径的映射。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:122`

<a id="artifact-dependencies"></a>

#### `dependencies`

```python
dependencies: Mapping[str, Artifact]
```

依赖名到 artifact 的映射。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:124`

<a id="artifact-metadata"></a>

#### `metadata`

```python
metadata: Mapping[str, object]
```

该 artifact 的元数据。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:126`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:142`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:150`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:169`

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:94`

<a id="artifactkind"></a>

### `ArtifactKind`

```python
type ArtifactKind = Literal['system', 'plan', 'program', 'native', 'project', 'bundle', 'model-program', 'target-program', 'source-project']
```

artifact 种类字面量。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:17`

<a id="artifactcachepolicy"></a>

### `ArtifactCachePolicy`

```python
type ArtifactCachePolicy = Literal['reuse', 'refresh', 'readonly']
```

缓存策略字面量。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:29`

<a id="open"></a>

### `open`

```python
def open(path: str | Path) -> ArtifactReader
```

打开轻量只读产物视图。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>path</code> | <code>str \| Path</code> | <code>—</code> | 当前格式产物目录或manifest.json路径。 |

**返回**

| 类型                        | 说明                                     |
| --------------------------- | ---------------------------------------- |
| <code>ArtifactReader</code> | 只消费请求文件、不加载执行引擎的读取器。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:61`

<a id="read_program"></a>

### `read_program`

```python
def read_program(path: str | Path) -> ModelProgram
```

从闭合产物恢复模型计划、设置与资源，不绑定运行后端。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>path</code> | <code>str \| Path</code> | <code>—</code> | 模型、目标或工程产物目录或manifest.json。 |

**返回**

| 类型                      | 说明                                         |
| ------------------------- | -------------------------------------------- |
| <code>ModelProgram</code> | 不依赖原始Python模型构造函数的ModelProgram。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:73`

<a id="read_target"></a>

### `read_target`

```python
def read_target(path: str | Path) -> TargetProgram
```

恢复确定目标的文件闭包与模型事实。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>path</code> | <code>str \| Path</code> | <code>—</code> | 保存的目标目录或 manifest.json 路径。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>TargetProgram</code> | 已校验的目标程序及其模型事实；执行函数由 runtime.bind 另行绑定。 |

**异常**

| 类型                           | 说明                                     |
| ------------------------------ | ---------------------------------------- |
| <code>ValueError</code>        | 产物不是受支持的目标，或声明的文件损坏。 |
| <code>FileNotFoundError</code> | 闭包中声明的文件缺失。                   |

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:87`

<a id="save"></a>

### `save`

```python
def save(value: ModelProgram | TargetProgram[object] | SourceProject, *, output_dir: str | Path, overwrite: bool = False) -> Path
```

将模型、目标或源码工程文件闭包原子保存到可搬迁目录。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>value</code> | <code>ModelProgram \| TargetProgram[object] \| SourceProject</code> | <code>—</code> | ModelProgram、TargetProgram 或 SourceProject，不接受当前运行状态。 |
| <code>output_dir</code> | <code>str \| Path</code> | <code>—</code> | 完整产物输出目录。 |
| <code>overwrite</code> | <code>bool</code> | <code>False</code> | 是否替换非空输出目录。 |

**返回**

| 类型              | 说明                 |
| ----------------- | -------------------- |
| <code>Path</code> | 保存目录的绝对路径。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/__init__.py:123`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:36`

<a id="artifactfile-assets"></a>

#### `ASSETS`

```python
ASSETS = 'assets'
```

外置载荷压缩包。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:38`

<a id="artifactfile-compiled_plan"></a>

#### `COMPILED_PLAN`

```python
COMPILED_PLAN = 'compiled_plan'
```

序列化后的编译计划。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:40`

<a id="artifactfile-prepared_resources"></a>

#### `PREPARED_RESOURCES`

```python
PREPARED_RESOURCES = 'prepared_resources'
```

后端无关的资源数学准备结果。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:42`

<a id="artifactfile-plan_summary"></a>

#### `PLAN_SUMMARY`

```python
PLAN_SUMMARY = 'plan_summary'
```

计划摘要与维度信息。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:44`

<a id="artifactfile-backend_source"></a>

#### `BACKEND_SOURCE`

```python
BACKEND_SOURCE = 'backend_source'
```

生成的后端源码。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:46`

<a id="artifactfile-layout"></a>

#### `LAYOUT`

```python
LAYOUT = 'layout'
```

状态与输入布局说明。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:48`

<a id="artifactfile-casadi_function_graph"></a>

#### `CASADI_FUNCTION_GRAPH`

```python
CASADI_FUNCTION_GRAPH = 'casadi_function_graph'
```

统一序列化的 CasADi 入口集合，保留各入口之间的共享函数身份。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:50`

<a id="artifactfile-continuous_function"></a>

#### `CONTINUOUS_FUNCTION`

```python
CONTINUOUS_FUNCTION = 'continuous_function'
```

连续部分函数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:52`

<a id="artifactfile-discrete_function"></a>

#### `DISCRETE_FUNCTION`

```python
DISCRETE_FUNCTION = 'discrete_function'
```

离散部分函数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:54`

<a id="artifactfile-constrain_function"></a>

#### `CONSTRAIN_FUNCTION`

```python
CONSTRAIN_FUNCTION = 'constrain_function'
```

约束函数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:56`

<a id="artifactfile-observe_function"></a>

#### `OBSERVE_FUNCTION`

```python
OBSERVE_FUNCTION = 'observe_function'
```

纯观测 CasADi 函数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:58`

<a id="artifactfile-flow_function"></a>

#### `FLOW_FUNCTION`

```python
FLOW_FUNCTION = 'flow_function'
```

可变时长连续流函数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:60`

<a id="artifactfile-native_module"></a>

#### `NATIVE_MODULE`

```python
NATIVE_MODULE = 'native_module'
```

编译好的本地模块。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:62`

<a id="artifactfile-native_resource_description"></a>

#### `NATIVE_RESOURCE_DESCRIPTION`

```python
NATIVE_RESOURCE_DESCRIPTION = 'native_resource_description'
```

native只读资源布局、模式与ABI描述。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:64`

<a id="artifactfile-native_resources"></a>

#### `NATIVE_RESOURCES`

```python
NATIVE_RESOURCES = 'native_resources'
```

C++初始化读取的模型绑定NPZ。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:66`

<a id="artifactfile-native_resource_build"></a>

#### `NATIVE_RESOURCE_BUILD`

```python
NATIVE_RESOURCE_BUILD = 'native_resource_build'
```

资源adapter及二进制对象的可重建输入归档。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:68`

<a id="artifactfile-generated_c_source"></a>

#### `GENERATED_C_SOURCE`

```python
GENERATED_C_SOURCE = 'generated_c_source'
```

生成的 C 源码。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:70`

<a id="artifactfile-generated_c_units"></a>

#### `GENERATED_C_UNITS`

```python
GENERATED_C_UNITS = 'generated_c_units'
```

C 编译单元、内部头文件与依赖计划的可搬迁源码归档。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:72`

<a id="artifactfile-generated_c_header"></a>

#### `GENERATED_C_HEADER`

```python
GENERATED_C_HEADER = 'generated_c_header'
```

生成的 C 头文件。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:74`

<a id="artifactfile-wrapper_source"></a>

#### `WRAPPER_SOURCE`

```python
WRAPPER_SOURCE = 'wrapper_source'
```

本地模块包装源码。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:76`

<a id="artifactfile-cmake_project"></a>

#### `CMAKE_PROJECT`

```python
CMAKE_PROJECT = 'cmake_project'
```

CMake 工程文件。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:78`

<a id="artifactfile-project_inventory"></a>

#### `PROJECT_INVENTORY`

```python
PROJECT_INVENTORY = 'project_inventory'
```

生成工程文件的相对路径、大小和内容校验清单。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:80`

<a id="artifactfile-deployment_info"></a>

#### `DEPLOYMENT_INFO`

```python
DEPLOYMENT_INFO = 'deployment_info'
```

部署 ABI 的维度与资源条件描述。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:82`

<a id="artifactfile-model_info"></a>

#### `MODEL_INFO`

```python
MODEL_INFO = 'model_info'
```

模型元信息。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:84`

<a id="artifactfile-readme"></a>

#### `README`

```python
README = 'readme'
```

产物说明文档。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:86`

<a id="artifactfile-configure_log"></a>

#### `CONFIGURE_LOG`

```python
CONFIGURE_LOG = 'configure_log'
```

配置阶段日志。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:88`

<a id="artifactfile-build_log"></a>

#### `BUILD_LOG`

```python
BUILD_LOG = 'build_log'
```

构建阶段日志。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:90`

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:33`
