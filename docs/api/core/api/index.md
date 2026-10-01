# fly_ruler_core.api

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

`fly_ruler_core` 公开声明 API 的汇总导出。

集中导出 block/system 装饰器、声明函数以及 `fr.math`、`fr.resource` 两个命名空间，供 `import fly_ruler_core as fr` 使用。

## 公开成员

| 名称 | 类型 | 定义位置 |
| --- | --- | --- |
| [`BlockDefinition`](definitions.md#blockdefinition) | 类 | [fly_ruler_core.api.definitions](definitions.md) |
| [`SystemDefinition`](definitions.md#systemdefinition) | 类 | [fly_ruler_core.api.definitions](definitions.md) |
| [`block`](definitions.md#block) | 函数 | [fly_ruler_core.api.definitions](definitions.md) |
| [`system`](definitions.md#system) | 函数 | [fly_ruler_core.api.definitions](definitions.md) |
| [`input`](declarations.md#input) | 函数 | [fly_ruler_core.api.declarations](declarations.md) |
| [`jacobian`](declarations.md#jacobian) | 函数 | [fly_ruler_core.api.declarations](declarations.md) |
| [`state`](declarations.md#state) | 函数 | [fly_ruler_core.api.declarations](declarations.md) |
| [`dstate`](declarations.md#dstate) | 函数 | [fly_ruler_core.api.declarations](declarations.md) |
| [`param`](declarations.md#param) | 函数 | [fly_ruler_core.api.declarations](declarations.md) |
| [`output`](declarations.md#output) | 函数 | [fly_ruler_core.api.declarations](declarations.md) |
| [`effects`](declarations.md#effects) | 函数 | [fly_ruler_core.api.declarations](declarations.md) |
| [`dynamics`](declarations.md#dynamics) | 函数 | [fly_ruler_core.api.declarations](declarations.md) |
| [`next_step`](declarations.md#next_step) | 函数 | [fly_ruler_core.api.declarations](declarations.md) |
| [`constrain`](declarations.md#constrain) | 函数 | [fly_ruler_core.api.declarations](declarations.md) |
| [`export`](declarations.md#export) | 函数 | [fly_ruler_core.api.declarations](declarations.md) |
| [`connect`](declarations.md#connect) | 函数 | [fly_ruler_core.api.declarations](declarations.md) |
| [`MathNamespace`](math_namespace.md#mathnamespace) | 类 | [fly_ruler_core.api.math_namespace](math_namespace.md) |
| [`math`](math_namespace.md#math) | 属性 | [fly_ruler_core.api.math_namespace](math_namespace.md) |
| [`ResourceNamespace`](resource_namespace.md#resourcenamespace) | 类 | [fly_ruler_core.api.resource_namespace](resource_namespace.md) |
| [`resource`](resource_namespace.md#resource) | 属性 | [fly_ruler_core.api.resource_namespace](resource_namespace.md) |
