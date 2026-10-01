# fly_ruler_core.codegen.python

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

生成 Python 后端模块。

公开编译器在三种后端方言中选择一种。内部使用者应直接构造 `PythonModuleGenerator`，不要继承它；算子语法属于相邻的 lowering 模块。

## 公开成员

| 名称 | 类型 | 定义位置 |
| --- | --- | --- |
| [`PythonBackend`](generator.md#pythonbackend) | 类 | [fly_ruler_core.codegen.python.generator](generator.md) |
| [`PythonModuleGenerator`](generator.md#pythonmodulegenerator) | 类 | [fly_ruler_core.codegen.python.generator](generator.md) |
