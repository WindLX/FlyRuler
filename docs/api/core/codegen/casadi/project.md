# fly_ruler_core.codegen.casadi.project

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

从 CasADi 模型生成可检视的独立 C++ 与 PX4 工程。

工程导出是 CasADi 二阶编译的非 Python 分支。它与 native Python 模块共用 `continuous`、`constrain`、`discrete` 三个函数，但把生成的 C 代码包在稳定的 C++ wrapper 之后。产物是供用户检视和扩展的源码，因此这里让生成过程保持线性、显式，不把输出的目录树藏在一组目标类之后。

## 公开成员

| 名称                                            | 类型     | 定义位置 |
| ----------------------------------------------- | -------- | -------- |
| [`CodegenProject`](#codegenproject)             | 类       | 本页     |
| [`CodegenProjectTarget`](#codegenprojecttarget) | 类型别名 | 本页     |

## 定义

<a id="codegenproject"></a>

### `CodegenProject`

```python
class CodegenProject(output_dir: Path, target: CodegenProjectTarget, artifact: Artifact | None, build_hint: str, compilation_report: CompilationReport)
```

描述一棵已导出给用户的源码树。

<a id="codegenproject-output_dir"></a>

#### `output_dir`

```python
output_dir: Path
```

用户可编辑的工程副本目录。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/project.py:36`

<a id="codegenproject-target"></a>

#### `target`

```python
target: CodegenProjectTarget
```

导出目标类型。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/project.py:38`

<a id="codegenproject-artifact"></a>

#### `artifact`

```python
artifact: Artifact | None
```

对应的不可变缓存 artifact，未落盘时为 `None`。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/project.py:40`

<a id="codegenproject-build_hint"></a>

#### `build_hint`

```python
build_hint: str
```

该工程的一行命令提示。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/project.py:42`

<a id="codegenproject-compilation_report"></a>

#### `compilation_report`

```python
compilation_report: CompilationReport
```

本次导出的编译报告。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/project.py:44`

<a id="codegenproject-__init__"></a>

#### `__init__`

```python
def __init__(output_dir: Path, target: CodegenProjectTarget, artifact: Artifact | None, build_hint: str, compilation_report: CompilationReport) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/project.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/project.py:32`

<a id="codegenprojecttarget"></a>

### `CodegenProjectTarget`

```python
type CodegenProjectTarget = Literal['cpp_project', 'px4_module']
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/project.py:28`
