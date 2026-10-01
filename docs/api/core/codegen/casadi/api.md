# fly_ruler_core.codegen.casadi.api

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

CasADi 第二阶段代码生成的公开分发入口。

后端编译与第二阶段代码生成刻意分开：前者把 SystemIR 变成可执行的 CasADi `CompiledModel`，后者把这个固定的符号模型变成 native Python 扩展或源码工程。本模块只校验这道边界并选择目标。native 的 artifact 生命周期在 `native` 中，C++ 与 PX4 工程的生命周期在 `project` 中。

## 公开成员

| 名称                  | 类型 | 定义位置 |
| --------------------- | ---- | -------- |
| [`codegen`](#codegen) | 函数 | 本页     |

## 定义

<a id="codegen"></a>

### `codegen`

```python
def codegen(model: CompiledModel[CasadiArray], spec: CodegenSpec) -> CompiledModel[NativeArray] | CodegenProject
```

从 CasADi 后端 artifact 生成一个目标产物。

native 模块沿用 CasADi 的算子能力与数值语义，本身不构成独立的 FlyRuler 后端。在这里拒绝其它后端的模型，可以避免后端校验散落到各个生成器里。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>CompiledModel[CasadiArray]</code> | <code>—</code> | CasADi 后端的已编译模型。 |
| <code>spec</code> | <code>CodegenSpec</code> | <code>—</code> | 目标规格，决定生成 native 模块还是 C++/PX4 源码工程。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>CompiledModel[NativeArray] \| CodegenProject</code> | native 目标返回可加载的扩展模块模型，工程目标返回 CodegenProject。 |

**异常**

| 类型                   | 说明                                            |
| ---------------------- | ----------------------------------------------- |
| <code>TypeError</code> | <code>model</code> 不是 CasADi 后端的编译产物。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/api.py:40`
