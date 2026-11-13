# fly_ruler_core.model.program

> 本页由 `fr-docs gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

定义模型程序与闭合的生成目标程序。

## 公开成员

| 名称                              | 类型 | 定义位置 |
| --------------------------------- | ---- | -------- |
| [`ModelProgram`](#modelprogram)   | 类   | 本页     |
| [`TargetProgram`](#targetprogram) | 类   | 本页     |

## 定义

<a id="modelprogram"></a>

### `ModelProgram`

```python
class ModelProgram
```

保存已检查计划、数值语义、规范布局、准备资源与独立资产。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>plan</code> | <code>PyCompiledPlan</code> | <code>—</code> | 通过检查的 Rust 编译计划。 |
| <code>settings</code> | <code>ModelSettings</code> | <code>—</code> | 随模型保存的数值设置。 |
| <code>system_ir</code> | <code>Mapping[str, object]</code> | <code>—</code> | 源模型拓扑；与调用方的可变容器隔离。 |
| <code>plan_bytes</code> | <code>bytes</code> | <code>—</code> | 原始序列化计划字节。 |
| <code>plan_key</code> | <code>str</code> | <code>—</code> | 准备或恢复阶段提供的计划语义身份。 |
| <code>description</code> | <code>ModelDescription</code> | <code>—</code> | 准备阶段固定的规范模型布局。 |
| <code>assets</code> | <code>SourceAssets</code> | <code>—</code> | 模型拥有的源资产与准备数学数组。 |
| <code>resources</code> | <code>PreparedResources</code> | <code>—</code> | 已固定的数学资源结果。 |
| <code>program_key</code> | <code>str</code> | <code>—</code> | 完整模型程序身份。 |

<a id="modelprogram-plan"></a>

#### `plan`

```python
plan: PyCompiledPlan
```

生成与检查共用的 Rust 编译计划。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/program.py:47`

<a id="modelprogram-settings"></a>

#### `settings`

```python
settings: ModelSettings
```

随模型保存的数值语义。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/program.py:49`

<a id="modelprogram-plan_bytes"></a>

#### `plan_bytes`

```python
plan_bytes: bytes = field(repr=False, compare=False)
```

原始计划编码；构造对象时保留既有字节。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/program.py:51`

<a id="modelprogram-plan_key"></a>

#### `plan_key`

```python
plan_key: str
```

准备或恢复阶段提供的计划语义身份。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/program.py:53`

<a id="modelprogram-description"></a>

#### `description`

```python
description: ModelDescription
```

规范变量布局与状态存储/切空间配对。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/program.py:55`

<a id="modelprogram-assets"></a>

#### `assets`

```python
assets: SourceAssets = field(repr=False, compare=False)
```

模型拥有的只读源数据与数学准备数组，可按键延迟读取。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/program.py:57`

<a id="modelprogram-resources"></a>

#### `resources`

```python
resources: PreparedResources
```

完整的后端无关准备资源，源声明仍由 system_ir 保留。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/program.py:59`

<a id="modelprogram-program_key"></a>

#### `program_key`

```python
program_key: str
```

覆盖实际布局、数值设置和准备资源的模型程序身份。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/program.py:61`

<a id="modelprogram-system_ir"></a>

#### `system_ir`

```python
system_ir: Mapping[str, object]
```

返回独立的 JSON 拓扑副本。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/program.py:110`

<a id="modelprogram-name"></a>

#### `name`

```python
name: str
```

返回准备或恢复阶段固定的根模型名。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/program.py:115`

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/program.py:31`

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

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/program.py:127`

<a id="targetprogram-artifact"></a>

#### `artifact`

```python
artifact: Artifact
```

包含生成文件完整闭包的不可变产物视图。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/program.py:129`

<a id="targetprogram-description"></a>

#### `description`

```python
description: TargetDescription
```

生成或恢复阶段提供的目标事实。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/program.py:131`

<a id="targetprogram-options"></a>

#### `options`

```python
options: CompileOptions = field(default_factory=CompileOptions)
```

此目标实际使用的生成选项。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/program.py:133`

<a id="targetprogram-compilation_report"></a>

#### `compilation_report`

```python
compilation_report: CompilationReport | None = None
```

生成过程报告；从路径恢复时可为空。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/program.py:135`

<a id="targetprogram-path"></a>

#### `path`

```python
path: Path
```

返回闭合目标产物目录。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/program.py:139`

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/program.py:123`
