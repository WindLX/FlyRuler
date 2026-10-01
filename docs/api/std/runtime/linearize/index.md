# fly_ruler_std.runtime.linearize

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

线性化模块。

基于 CasADi 符号 Jacobian 计算编译模型的线性状态空间表示。支持状态变换（相似变换），使 LQR / 极点配置等设计工具可直接使用。

## 公开成员

| 名称 | 类型 | 定义位置 |
| --- | --- | --- |
| [`LinearizationSpec`](spec.md#linearizationspec) | 类 | [fly_ruler_std.runtime.linearize.spec](spec.md) |
| [`LinearizationSolver`](solver.md#linearizationsolver) | 类 | [fly_ruler_std.runtime.linearize.solver](solver.md) |
| [`LinearizationResult`](result.md#linearizationresult) | 类 | [fly_ruler_std.runtime.linearize.result](result.md) |
