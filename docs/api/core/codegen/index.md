# fly_ruler_core.codegen

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

从 CasADi 模型生成 native 模块或独立源码工程的公开入口。

## 公开成员

| 名称 | 类型 | 定义位置 |
| --- | --- | --- |
| [`BackendCapabilityError`](errors.md#backendcapabilityerror) | 类 | [fly_ruler_core.codegen.errors](errors.md) |
| [`CodegenProject`](casadi/project.md#codegenproject) | 类 | [fly_ruler_core.codegen.casadi.project](casadi/project.md) |
| [`CodegenSpec`](casadi/spec.md#codegenspec) | 类型别名 | [fly_ruler_core.codegen.casadi.spec](casadi/spec.md) |
| [`CppProjectCodegenSpec`](casadi/spec.md#cppprojectcodegenspec) | 类 | [fly_ruler_core.codegen.casadi.spec](casadi/spec.md) |
| [`NativeCodegenSpec`](casadi/spec.md#nativecodegenspec) | 类 | [fly_ruler_core.codegen.casadi.spec](casadi/spec.md) |
| [`Px4ModuleCodegenSpec`](casadi/spec.md#px4modulecodegenspec) | 类 | [fly_ruler_core.codegen.casadi.spec](casadi/spec.md) |
| [`codegen`](#codegen) | 函数 | 本页 |

## 定义

<a id="codegen"></a>

### `codegen`

```python
def codegen(model: CompiledModel[CasadiArray], spec: CodegenSpec) -> object
```

按代码生成规格产出 native 模块或可独立构建的源码工程。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>CompiledModel[CasadiArray]</code> | <code>—</code> | 已完成第一阶段编译、带持久化 artifact 的 CasADi 模型。 |
| <code>spec</code> | <code>CodegenSpec</code> | <code>—</code> | 代码生成规格，决定产物是 native 模块、C++ 工程还是 PX4 模块。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>object</code> | 生成 native 模块时返回 NumPy 模型；生成源码工程时返回 |
| <code>object</code> | CodegenProject。具体返回类型由 <code>spec</code> 的重载决定。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>ImportError</code> | 当前环境缺少 <code>casadi</code> 或 <code>pybind11</code>。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/__init__.py:37`
