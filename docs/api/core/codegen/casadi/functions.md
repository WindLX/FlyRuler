# fly_ruler_core.codegen.casadi.functions

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

构造并持久化第二阶段代码生成使用的符号函数。

这里是后端编译与 C/C++ 生成之间的接缝。后端编译已经确定向量布局与积分语义，本模块只给这些可调用对象稳定的 CasADi 名称与序列化，使 native 重建不必重新构造庞大的符号图。

## 公开成员

| 名称 | 类型 | 定义位置 |
| --- | --- | --- |
| [`create_casadi_functions`](#create_casadi_functions) | 函数 | 本页 |
| [`load_or_create_casadi_functions`](#load_or_create_casadi_functions) | 函数 | 本页 |
| [`persist_casadi_functions`](#persist_casadi_functions) | 函数 | 本页 |

## 定义

<a id="create_casadi_functions"></a>

### `create_casadi_functions`

```python
def create_casadi_functions(model: CompiledModel[CasadiArray]) -> tuple[ca.Function, ca.Function, ca.Function]
```

把已编译模型的可调用对象转成标准 CasADi Function。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>CompiledModel[CasadiArray]</code> | <code>—</code> | CasADi 后端的已编译模型。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>tuple[ca.Function, ca.Function, ca.Function]</code> | <code>continuous_fn</code>、<code>constrain_fn</code>、<code>discrete_fn</code> 三个 Function。 |

> [!NOTE]
>
> 这里对 SX 输出统一 `densify`。生成的 C 只按 `nnz` 写入稀疏结果，若把稀疏输出直接接到稠密缓冲区，首个稀疏结果之后的切片都会错位。

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/functions.py:21`

<a id="load_or_create_casadi_functions"></a>

### `load_or_create_casadi_functions`

```python
def load_or_create_casadi_functions(model: CompiledModel[CasadiArray]) -> tuple[ca.Function, ca.Function, ca.Function]
```

优先从后端 artifact 加载标准函数，文件缺失时在内存中重建。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>CompiledModel[CasadiArray]</code> | <code>—</code> | CasADi 后端的已编译模型。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>tuple[ca.Function, ca.Function, ca.Function]</code> | <code>continuous_fn</code>、<code>constrain_fn</code>、<code>discrete_fn</code> 三个 Function。 |

**异常**

| 类型                    | 说明                                          |
| ----------------------- | --------------------------------------------- |
| <code>ValueError</code> | 后端 artifact 缺少任一 CasADi Function 文件。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/functions.py:86`

<a id="persist_casadi_functions"></a>

### `persist_casadi_functions`

```python
def persist_casadi_functions(model: CompiledModel[CasadiArray], directory: Path) -> tuple[ca.Function, ca.Function, ca.Function]
```

冷编译时创建标准函数并原子地发布到给定目录。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>CompiledModel[CasadiArray]</code> | <code>—</code> | CasADi 后端的已编译模型。 |
| <code>directory</code> | <code>Path</code> | <code>—</code> | 存放 <code>.casadi</code> 文件的目录，不存在时创建。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>tuple[ca.Function, ca.Function, ca.Function]</code> | <code>continuous_fn</code>、<code>constrain_fn</code>、<code>discrete_fn</code> 三个 Function。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/functions.py:121`
