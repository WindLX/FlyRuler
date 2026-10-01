# fly_ruler_core.codegen.python.resources

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

为生成的 Python 模块准备资源（插值表）模板上下文。

## 公开成员

| 名称                                                      | 类型 | 定义位置 |
| --------------------------------------------------------- | ---- | -------- |
| [`sanitize_identifier`](#sanitize_identifier)             | 函数 | 本页     |
| [`resource_map_from_plan`](#resource_map_from_plan)       | 函数 | 本页     |
| [`resource_template_context`](#resource_template_context) | 函数 | 本页     |

## 定义

<a id="sanitize_identifier"></a>

### `sanitize_identifier`

```python
def sanitize_identifier(name: str) -> str
```

把名称中不能出现在标识符里的字符替换成 `_`。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>name</code> | <code>str</code> | <code>—</code> | 原始名称，通常是资源的模型路径。 |

**返回**

| 类型             | 说明                                                 |
| ---------------- | ---------------------------------------------------- |
| <code>str</code> | 只含字母、数字与下划线的名称，可直接写进生成的源码。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/resources.py:20`

<a id="resource_map_from_plan"></a>

### `resource_map_from_plan`

```python
def resource_map_from_plan(plan: PyCompiledPlan) -> ResourceMap
```

从 Rust 的 `PyCompiledPlan` 读出规范化后的资源 payload 映射。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>plan</code> | <code>PyCompiledPlan</code> | <code>—</code> | 已编译的模型计划。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>ResourceMap</code> | 资源路径到 payload 字典的映射，供生成代码按引用加载。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/resources.py:32`

<a id="resource_template_context"></a>

### `resource_template_context`

```python
def resource_template_context(resource_map: Mapping[str, Mapping[str, object]] | None, *, backend_name: str, lowering: CasADiExpressionLowerer | NumPyLikeExpressionLowerer) -> list[dict[str, object]]
```

把资源规格转换成 `resource_init.jinja2` 可用的上下文项。

逐项校验插值网格与值的形状，再交给 lowering 生成网格与取值表达式。CasADi 分支按输出通道拆成 Fortran 序标量表，其余后端输出紧凑的角点选择器。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>resource_map</code> | <code>Mapping[str, Mapping[str, object]] \| None</code> | <code>—</code> | 资源路径到 payload 的映射；为 <code>None</code> 时不生成任何项。 |
| <code>backend_name</code> | <code>str</code> | <code>—</code> | 目标后端名，<code>"casadi"</code> 走插值函数分支。 |
| <code>lowering</code> | <code>CasADiExpressionLowerer \| NumPyLikeExpressionLowerer</code> | <code>—</code> | 表达式降级器，决定网格与取值在源码里的写法。 |

**返回**

| 类型                                 | 说明                           |
| ------------------------------------ | ------------------------------ |
| <code>list[dict[str, object]]</code> | 每个资源一项的模板上下文列表。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>ValueError</code> | 资源缺少插值网格、多维插值使用非 linear 方法， 或 values 的前导形状与网格不匹配。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/python/resources.py:44`
