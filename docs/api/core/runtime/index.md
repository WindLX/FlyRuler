# fly_ruler_core.runtime

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

fly_ruler_core 的运行时公开入口。

导出已编译模型的向量视图（`CompiledModel`、`VariableView`、`VariableInfo`）以及后端数组与取值类型别名，供模型代码在不接触编译计划细节的情况下读写扁平 ABI 向量。

## 公开成员

| 名称 | 类型 | 定义位置 |
| --- | --- | --- |
| [`NumpyArray`](backend.md#numpyarray) | 类型别名 | [fly_ruler_core.runtime.backend](backend.md) |
| [`JaxArray`](backend.md#jaxarray) | 类型别名 | [fly_ruler_core.runtime.backend](backend.md) |
| [`CasadiArray`](backend.md#casadiarray) | 类型别名 | [fly_ruler_core.runtime.backend](backend.md) |
| [`BuildValue`](backend.md#buildvalue) | 类型别名 | [fly_ruler_core.runtime.backend](backend.md) |
| [`RuntimeInput`](backend.md#runtimeinput) | 类型别名 | [fly_ruler_core.runtime.backend](backend.md) |
| [`CompiledModel`](model.md#compiledmodel) | 类 | [fly_ruler_core.runtime.model](model.md) |
| [`VariableInfo`](variable.md#variableinfo) | 类 | [fly_ruler_core.runtime.variable](variable.md) |
| [`VariableView`](variable.md#variableview) | 类 | [fly_ruler_core.runtime.variable](variable.md) |
