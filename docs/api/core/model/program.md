# fly_ruler_core.model.program

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

定义后端无关的已准备模型程序及其唯一模型事实。

## 公开成员

| 名称                            | 类型 | 定义位置 |
| ------------------------------- | ---- | -------- |
| [`ModelProgram`](#modelprogram) | 类   | 本页     |

## 定义

<a id="modelprogram"></a>

### `ModelProgram`

```python
class ModelProgram
```

拥有完整数值语义、布局、初始化、模型分析与准备资源的模型程序。

布局和分析来自保存计划；诊断目录来自源 IR。不能另传不一致的投影。目标和运行实例组合此对象，不复制模型事实或保存活跃仿真状态。

<a id="modelprogram-plan"></a>

#### `plan`

```python
plan: PyCompiledPlan = field(repr=False, compare=False)
```

生成与检查共用的 Rust 编译计划。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/program.py:32`

<a id="modelprogram-settings"></a>

#### `settings`

```python
settings: ModelSettings
```

随模型保存的数值语义。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/program.py:34`

<a id="modelprogram-plan_bytes"></a>

#### `plan_bytes`

```python
plan_bytes: bytes = field(repr=False, compare=False)
```

与 plan 对应的原始编码。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/program.py:36`

<a id="modelprogram-plan_key"></a>

#### `plan_key`

```python
plan_key: str
```

准备或恢复阶段提供的计划语义身份。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/program.py:38`

<a id="modelprogram-layout"></a>

#### `layout`

```python
layout: ModelLayout
```

规范变量布局与状态存储/切空间配对。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/program.py:40`

<a id="modelprogram-initialization"></a>

#### `initialization`

```python
initialization: ModelInitialization
```

显式默认值与完整初始向量的唯一打包规则。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/program.py:42`

<a id="modelprogram-analysis"></a>

#### `analysis`

```python
analysis: ModelAnalysis
```

与目标裁切策略无关的逻辑根及依赖切片。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/program.py:44`

<a id="modelprogram-assets"></a>

#### `assets`

```python
assets: SourceAssets = field(repr=False, compare=False)
```

模型拥有的只读或延迟读取资产。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/program.py:46`

<a id="modelprogram-resources"></a>

#### `resources`

```python
resources: PreparedResources
```

已经固定的后端无关数学准备结果。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/program.py:48`

<a id="modelprogram-program_key"></a>

#### `program_key`

```python
program_key: str
```

覆盖计划、设置、布局与准备资源的模型身份。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/program.py:50`

<a id="modelprogram-effect_catalog"></a>

#### `effect_catalog`

```python
effect_catalog: Mapping[str, str] | None = field(compare=False)
```

完整诊断路径到组名的只读目录，含构建时裁掉的项。旧产物为 None。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/program.py:52`

<a id="modelprogram-system_ir"></a>

#### `system_ir`

```python
system_ir: Mapping[str, object]
```

返回独立的 JSON 拓扑副本。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/program.py:136`

<a id="modelprogram-name"></a>

#### `name`

```python
name: str
```

返回准备或恢复阶段固定的根模型名。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/program.py:141`

<a id="modelprogram-effect_groups"></a>

#### `effect_groups`

```python
effect_groups: tuple[str, ...] | None
```

返回目录中的全部组名（去重、排序）；旧产物为 None。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/program.py:146`

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/program.py:24`
