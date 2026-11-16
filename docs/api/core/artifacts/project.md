# fly_ruler_core.artifacts.project

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

可恢复源码工程的确定描述与模型、文件闭包组合。

## 公开成员

| 名称                                        | 类型 | 定义位置 |
| ------------------------------------------- | ---- | -------- |
| [`SourceProject`](#sourceproject)           | 类   | 本页     |
| [`ProjectDescription`](#projectdescription) | 类   | 本页     |

## 定义

<a id="sourceproject"></a>

### `SourceProject`

```python
class SourceProject
```

组合来源模型、确定工程描述和保持原目录结构的文件闭包。

<a id="sourceproject-program"></a>

#### `program`

```python
program: ModelProgram
```

由工程自身闭包恢复的模型；资产不依赖原生成缓存。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:86`

<a id="sourceproject-description"></a>

#### `description`

```python
description: ProjectDescription
```

有效构建、执行与生成事实。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:88`

<a id="sourceproject-artifact"></a>

#### `artifact`

```python
artifact: Artifact
```

校验通过的完整源码工程文件闭包。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:90`

<a id="sourceproject-compilation_report"></a>

#### `compilation_report`

```python
compilation_report: CompilationReport | None = None
```

本次导出操作的报告；从路径恢复时为 None。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:92`

<a id="sourceproject-output_dir"></a>

#### `output_dir`

```python
output_dir: Path
```

返回当前工程根目录；不另存生成时的绝对路径。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:96`

<a id="sourceproject-target"></a>

#### `target`

```python
target: Literal['cpp_project', 'px4_module']
```

返回实际源码工程类别。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:101`

<a id="sourceproject-build_hint"></a>

#### `build_hint`

```python
build_hint: str
```

按当前位置给出构建命令；PX4 命令在其 checkout 中执行。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:106`

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:82`

<a id="projectdescription"></a>

### `ProjectDescription`

```python
class ProjectDescription
```

工程生成时固定的构建要求和执行事实，不包含导出机的运行 ABI。

<a id="projectdescription-kind"></a>

#### `kind`

```python
kind: Literal['cpp_project', 'px4_module']
```

独立 C++ 工程或 PX4 外部模块。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:31`

<a id="projectdescription-name"></a>

#### `name`

```python
name: str
```

生成器实际采用的规范工程名。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:33`

<a id="projectdescription-library_target"></a>

#### `library_target`

```python
library_target: str
```

CMake 实际库目标名；PX4 为 modules__<module_name>。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:35`

<a id="projectdescription-module_name"></a>

#### `module_name`

```python
module_name: str | None
```

PX4 实际模块名；独立 C++ 工程为 None。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:37`

<a id="projectdescription-build_system"></a>

#### `build_system`

```python
build_system: Literal['cmake', 'px4']
```

构建入口；读取工程不会启动构建。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:39`

<a id="projectdescription-cmake_minimum"></a>

#### `cmake_minimum`

```python
cmake_minimum: str | None
```

工程要求的最低 CMake 版本；None 表示由 PX4 checkout 决定。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:41`

<a id="projectdescription-cxx_standard"></a>

#### `cxx_standard`

```python
cxx_standard: int
```

生成 C++ 包装的语言版本。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:43`

<a id="projectdescription-resource_mode"></a>

#### `resource_mode`

```python
resource_mode: Literal['external_npz', 'embedded']
```

固定资源的外置或链接部署方式。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:45`

<a id="projectdescription-denormal_mode"></a>

#### `denormal_mode`

```python
denormal_mode: Literal['inherit', 'flush_to_zero']
```

数值入口实际使用的线程浮点策略。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:47`

<a id="projectdescription-resource_abi_version"></a>

#### `resource_abi_version`

```python
resource_abi_version: int
```

固定资源 ABI；没有资源时为零。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:49`

<a id="projectdescription-generator_version"></a>

#### `generator_version`

```python
generator_version: str
```

执行工程生成的 fly-ruler 发行版本。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:51`

<a id="projectdescription-casadi_version"></a>

#### `casadi_version`

```python
casadi_version: str
```

生成 C 源码所用的 CasADi 版本。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:53`

<a id="projectdescription-source_target_key"></a>

#### `source_target_key`

```python
source_target_key: str | None
```

复用保存图时的来源目标身份；直接从模型生成时为 None。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:55`

<a id="projectdescription-entries"></a>

#### `entries`

```python
entries: Mapping[str, EntryContract]
```

生成器实际交付的五类入口声明。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:57`

<a id="projectdescription-optimization"></a>

#### `optimization`

```python
optimization: OptimizationReport
```

生成时固定的依赖裁切结果。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:59`

<a id="projectdescription-block_decisions"></a>

#### `block_decisions`

```python
block_decisions: tuple[BlockRepresentation, ...]
```

实际 Block 表示及选择依据，不包含操作耗时。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:61`

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:27`
