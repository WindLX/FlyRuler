# fly_ruler_core.codegen.casadi

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

CasADi 符号函数与第二阶段代码生成的内部实现。

本包在 `Compiler` 产出 CasADi `CompiledModel` 之后开始工作，各模块按执行顺序覆盖完整生命周期：

- `functions`：给后端可调用对象稳定的 CasADi Function 名、紧凑的扁平 ABI 以及持久的 `.casadi` 序列化。
- `spec`：定义三种面向目标的公开配置。这里刻意不设基类，避免基类携带对其它目标没有意义的字段。
- `api`：校验 CasADi 边界并分发，本身不做生成。
- `native` 与 `project`：各自负责一条完整的目标生命周期。ArtifactStore 负责加锁、校验和与 manifest；`builder` 只负责外部的 CMake 进程。

本包不实现第四种数值后端。native、独立 C++ 与 PX4 产物沿用 CasADi 后端 artifact 已经确定的算子语义。

## 公开成员

| 名称 | 类型 | 定义位置 |
| --- | --- | --- |
| [`api`](api.md) | 模块 | [fly_ruler_core.codegen.casadi.api](api.md) |
| [`spec`](spec.md) | 模块 | [fly_ruler_core.codegen.casadi.spec](spec.md) |
| [`functions`](functions.md) | 模块 | [fly_ruler_core.codegen.casadi.functions](functions.md) |
| [`builder`](builder.md) | 模块 | [fly_ruler_core.codegen.casadi.builder](builder.md) |
| [`native`](native.md) | 模块 | [fly_ruler_core.codegen.casadi.native](native.md) |
| [`project`](project.md) | 模块 | [fly_ruler_core.codegen.casadi.project](project.md) |
