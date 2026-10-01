# fly_ruler_core.codegen.casadi.project

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

从 CasADi 模型生成可检视的独立 C++ 与 PX4 工程。

工程导出是 CasADi 二阶编译的非 Python 分支。它与 native Python 模块共用 `continuous`、`constrain`、`discrete` 三个函数，但把生成的 C 代码包在稳定的 C++ wrapper 之后。产物是供用户检视和扩展的源码，因此这里让生成过程保持线性、显式，不把输出的目录树藏在一组目标类之后。

## 公开成员

| 名称                                            | 类型     | 定义位置 |
| ----------------------------------------------- | -------- | -------- |
| [`CodegenProjectTarget`](#codegenprojecttarget) | 类型别名 | 本页     |
| [`CodegenProject`](#codegenproject)             | 类       | 本页     |
| [`codegen_project`](#codegen_project)           | 函数     | 本页     |

## 定义

<a id="codegenprojecttarget"></a>

### `CodegenProjectTarget`

```python
type CodegenProjectTarget = Literal['cpp_project', 'px4_module']
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/project.py:28`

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

<a id="codegen_project"></a>

### `codegen_project`

```python
def codegen_project(model: CompiledModel[CasadiArray], spec: CppProjectCodegenSpec | Px4ModuleCodegenSpec) -> CodegenProject
```

生成、缓存并导出完整的 C++ 或 PX4 源码工程。

工程有两个位置，用途不同：`cached_project` 在模型 artifact 内按内容寻址且不可变，`output_dir` 是可编辑的用户副本。命中缓存时只刷新后者。下面的冷路径按文件创建顺序展开，不把每个目录或模板组拆成只用一次的私有辅助函数。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>CompiledModel[CasadiArray]</code> | <code>—</code> | CasADi 后端的已编译模型，必须带持久 artifact。 |
| <code>spec</code> | <code>CppProjectCodegenSpec \| Px4ModuleCodegenSpec</code> | <code>—</code> | C++ 工程或 PX4 模块的导出配置。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>CodegenProject</code> | 描述导出目录、构建提示与编译报告的 CodegenProject。 |

**异常**

| 类型                    | 说明                               |
| ----------------------- | ---------------------------------- |
| <code>ValueError</code> | 模型没有持久化的 CasADi artifact。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/project.py:48`
