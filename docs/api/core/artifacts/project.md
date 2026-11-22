# fly_ruler_core.artifacts.project

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

可恢复源码工程的确定描述与模型、文件闭包组合。

## 公开成员

| 名称                                        | 类型 | 定义位置 |
| ------------------------------------------- | ---- | -------- |
| [`ProjectBuild`](#projectbuild)             | 类   | 本页     |
| [`SourceProject`](#sourceproject)           | 类   | 本页     |
| [`ProjectDescription`](#projectdescription) | 类   | 本页     |
| [`CppInterface`](#cppinterface)             | 类   | 本页     |

## 定义

<a id="projectbuild"></a>

### `ProjectBuild`

```python
class ProjectBuild(name: str, library_target: str, smoke_target: str | None, module_target: str | None, cpp: CppInterface, module_name: str | None, build_system: Literal['cmake', 'px4'], cmake_minimum: str | None, cxx_standard: int, resource_mode: Literal['none', 'external_npz', 'embedded'], denormal_mode: Literal['inherit', 'flush_to_zero'], resource_abi_version: int, generator_version: str, casadi_version: str, source_target_key: str | None)
```

独立工程的有效构建要求；也是部署描述中 project 段的格式。

<a id="projectbuild-name"></a>

#### `name`

```python
name: str
```

生成器实际采用的规范工程名。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:58`

<a id="projectbuild-library_target"></a>

#### `library_target`

```python
library_target: str
```

消费者可链接的身份限定数学库目标，两类工程语义相同。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:60`

<a id="projectbuild-smoke_target"></a>

#### `smoke_target`

```python
smoke_target: str | None
```

独立 C++ 工程的实际 smoke 目标；PX4 为 None。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:62`

<a id="projectbuild-module_target"></a>

#### `module_target`

```python
module_target: str | None
```

PX4 模块目标，与其链接的数学库分开；独立工程为 None。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:64`

<a id="projectbuild-cpp"></a>

#### `cpp`

```python
cpp: CppInterface
```

模型头、类型和构造方式的确定消费接口。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:66`

<a id="projectbuild-module_name"></a>

#### `module_name`

```python
module_name: str | None
```

PX4 实际模块名；独立 C++ 工程为 None。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:68`

<a id="projectbuild-build_system"></a>

#### `build_system`

```python
build_system: Literal['cmake', 'px4']
```

构建入口；读取工程不会启动构建。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:70`

<a id="projectbuild-cmake_minimum"></a>

#### `cmake_minimum`

```python
cmake_minimum: str | None
```

工程要求的最低 CMake 版本；None 表示由 PX4 checkout 决定。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:72`

<a id="projectbuild-cxx_standard"></a>

#### `cxx_standard`

```python
cxx_standard: int
```

生成 C++ 包装的语言版本。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:74`

<a id="projectbuild-resource_mode"></a>

#### `resource_mode`

```python
resource_mode: Literal['none', 'external_npz', 'embedded']
```

固定资源的外置或链接部署方式。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:76`

<a id="projectbuild-denormal_mode"></a>

#### `denormal_mode`

```python
denormal_mode: Literal['inherit', 'flush_to_zero']
```

数值入口实际使用的线程浮点策略。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:78`

<a id="projectbuild-resource_abi_version"></a>

#### `resource_abi_version`

```python
resource_abi_version: int
```

固定资源 ABI；没有资源时为零。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:80`

<a id="projectbuild-generator_version"></a>

#### `generator_version`

```python
generator_version: str
```

执行工程生成的 fly-ruler 发行版本。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:82`

<a id="projectbuild-casadi_version"></a>

#### `casadi_version`

```python
casadi_version: str
```

生成 C 源码所用的 CasADi 版本。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:84`

<a id="projectbuild-source_target_key"></a>

#### `source_target_key`

```python
source_target_key: str | None
```

复用保存图时的来源目标身份；直接从模型生成时为 None。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:86`

<a id="projectbuild-__init__"></a>

#### `__init__`

```python
def __init__(name: str, library_target: str, smoke_target: str | None, module_target: str | None, cpp: CppInterface, module_name: str | None, build_system: Literal['cmake', 'px4'], cmake_minimum: str | None, cxx_standard: int, resource_mode: Literal['none', 'external_npz', 'embedded'], denormal_mode: Literal['inherit', 'flush_to_zero'], resource_abi_version: int, generator_version: str, casadi_version: str, source_target_key: str | None) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:54`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:136`

<a id="sourceproject-description"></a>

#### `description`

```python
description: ProjectDescription
```

有效构建、执行与生成事实。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:138`

<a id="sourceproject-artifact"></a>

#### `artifact`

```python
artifact: Artifact
```

校验通过的完整源码工程文件闭包。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:140`

<a id="sourceproject-compilation_report"></a>

#### `compilation_report`

```python
compilation_report: CompilationReport | None = None
```

本次导出操作的报告；从路径恢复时为 None。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:142`

<a id="sourceproject-output_dir"></a>

#### `output_dir`

```python
output_dir: Path
```

返回当前工程根目录；不另存生成时的绝对路径。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:146`

<a id="sourceproject-target"></a>

#### `target`

```python
target: Literal['cpp_project', 'px4_module']
```

返回实际源码工程类别。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:151`

<a id="sourceproject-build_hint"></a>

#### `build_hint`

```python
build_hint: str
```

按当前位置给出构建命令；PX4 命令在其 checkout 中执行。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:156`

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:132`

<a id="projectdescription"></a>

### `ProjectDescription`

```python
class ProjectDescription
```

继承 ProjectBuild 的库目标、C++ 接口与资源设置，并关联实际入口和优化结果。

<a id="projectdescription-kind"></a>

#### `kind`

```python
kind: Literal['cpp_project', 'px4_module']
```

独立 C++ 工程或 PX4 外部模块。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:94`

<a id="projectdescription-entries"></a>

#### `entries`

```python
entries: Mapping[str, EntryContract]
```

生成器实际交付的五类入口声明。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:96`

<a id="projectdescription-optimization"></a>

#### `optimization`

```python
optimization: OptimizationReport
```

生成时固定的依赖裁切结果。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:98`

<a id="projectdescription-block_decisions"></a>

#### `block_decisions`

```python
block_decisions: tuple[BlockRepresentation, ...]
```

实际 Block 表示及选择依据，不包含操作耗时。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:100`

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:90`

<a id="cppinterface"></a>

### `CppInterface`

```python
class CppInterface(version: Literal[1], header: str, model_type: str, constructor: Literal['default', 'resource_path'], c_symbol_prefix: str)
```

生成工程实际提供的 C++ 消费入口，不包含模型数学或宿主绝对路径。

<a id="cppinterface-version"></a>

#### `version`

```python
version: Literal[1]
```

公共接口版本：实例工作区独占，同一实例串行、不同实例可并行求值。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:31`

<a id="cppinterface-header"></a>

#### `header`

```python
header: str
```

通过工程的 PUBLIC include 目录包含的模型头路径。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:33`

<a id="cppinterface-model_type"></a>

#### `model_type`

```python
model_type: str
```

包含工程身份的完全限定模型类型。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:35`

<a id="cppinterface-constructor"></a>

#### `constructor`

```python
constructor: Literal['default', 'resource_path']
```

无参数构造，或显式接收资源包 filesystem::path。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:37`

<a id="cppinterface-c_symbol_prefix"></a>

#### `c_symbol_prefix`

```python
c_symbol_prefix: str
```

本工程拥有的 C 定义采用的物理符号前缀。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:39`

<a id="cppinterface-__init__"></a>

#### `__init__`

```python
def __init__(version: Literal[1], header: str, model_type: str, constructor: Literal['default', 'resource_path'], c_symbol_prefix: str) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/project.py:27`
