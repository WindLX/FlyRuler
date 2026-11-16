# fly_ruler_core

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

FlyRuler 统一用户入口：声明模型，并按阶段准备、生成、绑定与交付。

用户代码使用 `import fly_ruler_core as fr`：声明直接调用 `fr.block`、 `fr.state` 等入口；编译、目标选择、执行、保存与工程导出分别使用 `fr.compiler`、`fr.targets`、`fr.runtime`、`fr.artifacts` 和 `fr.projects`。对象契约与实现仍归所属公开模块，不在包根重复包装。

## 公开成员

| 名称 | 类型 | 定义位置 |
| --- | --- | --- |
| [`api`](api/index.md) | 模块 | [fly_ruler_core.api](api/index.md) |
| [`compiler`](compiler/index.md) | 模块 | [fly_ruler_core.compiler](compiler/index.md) |
| [`targets`](targets.md) | 模块 | [fly_ruler_core.targets](targets.md) |
| [`runtime`](runtime/index.md) | 模块 | [fly_ruler_core.runtime](runtime/index.md) |
| [`artifacts`](artifacts/index.md) | 模块 | [fly_ruler_core.artifacts](artifacts/index.md) |
| [`projects`](projects.md) | 模块 | [fly_ruler_core.projects](projects.md) |
| [`ModelSettings`](model/settings.md#modelsettings) | 类 | [fly_ruler_core.model.settings](model/settings.md) |
| [`CompileOptions`](codegen/options.md#compileoptions) | 类 | [fly_ruler_core.codegen.options](codegen/options.md) |
| [`OperationContext`](operation.md#operationcontext) | 类 | [fly_ruler_core.operation](operation.md) |
| [`BuildOptions`](api/index.md#buildoptions) | 类 | [fly_ruler_core.api](api/index.md) |
| [`build_options`](api/index.md#build_options) | 函数 | [fly_ruler_core.api](api/index.md) |
| [`BuildBudgetError`](api/index.md#buildbudgeterror) | 类 | [fly_ruler_core.api](api/index.md) |
| [`BlockDefinition`](api/index.md#blockdefinition) | 类 | [fly_ruler_core.api](api/index.md) |
| [`ConfiguredBlockDefinition`](api/index.md#configuredblockdefinition) | 类 | [fly_ruler_core.api](api/index.md) |
| [`ConfiguredSystemDefinition`](api/index.md#configuredsystemdefinition) | 类 | [fly_ruler_core.api](api/index.md) |
| [`SystemDefinition`](api/index.md#systemdefinition) | 类 | [fly_ruler_core.api](api/index.md) |
| [`block`](api/index.md#block) | 函数 | [fly_ruler_core.api](api/index.md) |
| [`system`](api/index.md#system) | 函数 | [fly_ruler_core.api](api/index.md) |
| [`time`](api/index.md#time) | 函数 | [fly_ruler_core.api](api/index.md) |
| [`input`](api/index.md#input) | 函数 | [fly_ruler_core.api](api/index.md) |
| [`jacobian`](api/index.md#jacobian) | 函数 | [fly_ruler_core.api](api/index.md) |
| [`state`](api/index.md#state) | 函数 | [fly_ruler_core.api](api/index.md) |
| [`dstate`](api/index.md#dstate) | 函数 | [fly_ruler_core.api](api/index.md) |
| [`param`](api/index.md#param) | 函数 | [fly_ruler_core.api](api/index.md) |
| [`output`](api/index.md#output) | 函数 | [fly_ruler_core.api](api/index.md) |
| [`effect`](api/index.md#effect) | 函数 | [fly_ruler_core.api](api/index.md) |
| [`dynamics`](api/index.md#dynamics) | 函数 | [fly_ruler_core.api](api/index.md) |
| [`next_step`](api/index.md#next_step) | 函数 | [fly_ruler_core.api](api/index.md) |
| [`constrain`](api/index.md#constrain) | 函数 | [fly_ruler_core.api](api/index.md) |
| [`export`](api/index.md#export) | 函数 | [fly_ruler_core.api](api/index.md) |
| [`connect`](api/index.md#connect) | 函数 | [fly_ruler_core.api](api/index.md) |
| [`math`](api/index.md#math) | 属性 | [fly_ruler_core.api](api/index.md) |
| [`resource`](api/index.md#resource) | 属性 | [fly_ruler_core.api](api/index.md) |
