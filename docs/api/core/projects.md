# fly_ruler_core.projects

> 本页由 `fr-docs gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

将模型程序或已生成目标导出为独立源码工程。

## 公开成员

| 名称                              | 类型 | 定义位置 |
| --------------------------------- | ---- | -------- |
| [`SourceProject`](#sourceproject) | 类   | 本页     |
| [`export`](#export)               | 函数 | 本页     |

## 定义

<a id="sourceproject"></a>

### `SourceProject`

```python
class SourceProject
```

已交付的可独立构建工程、模型闭包和部署描述。

<a id="sourceproject-output_dir"></a>

#### `output_dir`

```python
output_dir: Path
```

交付工程根目录。

实现位置：`packages/fly_ruler/python/fly_ruler_core/projects.py:25`

<a id="sourceproject-target"></a>

#### `target`

```python
target: str
```

工程目标种类。

实现位置：`packages/fly_ruler/python/fly_ruler_core/projects.py:27`

<a id="sourceproject-artifact"></a>

#### `artifact`

```python
artifact: Artifact
```

闭合source-project清单与文件视图。

实现位置：`packages/fly_ruler/python/fly_ruler_core/projects.py:29`

<a id="sourceproject-build_hint"></a>

#### `build_hint`

```python
build_hint: str
```

构建工程的命令提示。

实现位置：`packages/fly_ruler/python/fly_ruler_core/projects.py:31`

<a id="sourceproject-compilation_report"></a>

#### `compilation_report`

```python
compilation_report: CompilationReport
```

工程生成和缓存事件报告。

实现位置：`packages/fly_ruler/python/fly_ruler_core/projects.py:33`

实现位置：`packages/fly_ruler/python/fly_ruler_core/projects.py:21`

<a id="export"></a>

### `export`

```python
def export(source: ModelProgram | TargetProgram[object], *, target: CppTarget | Px4Target, output_dir: str | Path, context: OperationContext | None = None, overwrite: bool = False) -> SourceProject
```

导出现有C++或PX4工程，并写入统一的完整部署描述。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>source</code> | <code>ModelProgram \| TargetProgram[object]</code> | <code>—</code> | 后端无关程序或已经生成的目标程序。 |
| <code>target</code> | <code>CppTarget \| Px4Target</code> | <code>—</code> | CppTarget或Px4Target工程设置。 |
| <code>output_dir</code> | <code>str \| Path</code> | <code>—</code> | 用户拥有的交付目录。 |
| <code>context</code> | <code>OperationContext \| None</code> | <code>None</code> | 显式存储、缓存和报告设置。 |
| <code>overwrite</code> | <code>bool</code> | <code>False</code> | 是否替换非空输出目录。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>SourceProject</code> | 可独立构建的SourceProject，含本地模型闭包和完整文件清单。 |

**异常**

| 类型                           | 说明                           |
| ------------------------------ | ------------------------------ |
| <code>TypeError</code>         | 源程序或工程目标类型不受支持。 |
| <code>FileExistsError</code>   | 输出目录非空且不允许覆盖。     |
| <code>FileNotFoundError</code> | 只读缓存缺少必要阶段。         |
| <code>RuntimeError</code>      | 工程lowering或生成失败。       |

实现位置：`packages/fly_ruler/python/fly_ruler_core/projects.py:37`
