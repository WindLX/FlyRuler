# fly_ruler_core.codegen.capabilities

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

生成 NumPy、CasADi 与 JAX 代码时各算子的能力声明。

元数据推断回答表达式在结构上是否有意义，本模块回答的是另一个问题：某个数值后端能否保持它的值与导数语义。校验发生在渲染源码之前，因此不支持的算子会带上模型路径被报出，而不是稍后变成缺失的 `np.*` 或 `ca.*` 属性。

## 公开成员

| 名称 | 类型 | 定义位置 |
| --- | --- | --- |
| [`PythonBackendName`](#pythonbackendname) | 类型别名 | 本页 |
| [`validate_backend_capabilities`](#validate_backend_capabilities) | 函数 | 本页 |

## 定义

<a id="pythonbackendname"></a>

### `PythonBackendName`

```python
type PythonBackendName = Literal['numpy', 'casadi', 'jax']
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/capabilities.py:15`

<a id="validate_backend_capabilities"></a>

### `validate_backend_capabilities`

```python
def validate_backend_capabilities(plan: PyCompiledPlan, backend: PythonBackendName) -> frozenset[str]
```

在生成后端源码前校验计划中持久化的全部表达式。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>plan</code> | <code>PyCompiledPlan</code> | <code>—</code> | 已编译的模型计划，遍历其中每个 block 的状态输出、输入输出、 动力学、下一步、约束与 effect 表达式。 |
| <code>backend</code> | <code>PythonBackendName</code> | <code>—</code> | 目标后端名，可选 <code>"numpy"</code>、<code>"casadi"</code> 或 <code>"jax"</code>。 |

**返回**

| 类型                        | 说明                                   |
| --------------------------- | -------------------------------------- |
| <code>frozenset[str]</code> | 计划中实际出现且通过校验的算子名集合。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>ValueError</code> | 某个表达式节点没有算子名。 |
| <code>BackendCapabilityError</code> | 算子缺少能力声明、被该后端标记为不支持， 或 CasADi 的 norm、max_reduce、min_reduce 使用了不支持的参数形式。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/capabilities.py:137`
