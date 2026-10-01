# fly_ruler_std.libs.linear_system

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

线性系统分析、设计与综合工具库。

对标 MATLAB Control System Toolbox 的核心功能。

## 公开成员

| 名称 | 类型 | 定义位置 |
| --- | --- | --- |
| [`controllable_canonical_form`](canonical.md#controllable_canonical_form) | 函数 | [fly_ruler_std.libs.linear_system.canonical](canonical.md) |
| [`observable_canonical_form`](canonical.md#observable_canonical_form) | 函数 | [fly_ruler_std.libs.linear_system.canonical](canonical.md) |
| [`tf2ss`](canonical.md#tf2ss) | 函数 | [fly_ruler_std.libs.linear_system.canonical](canonical.md) |
| [`ss2tf`](canonical.md#ss2tf) | 函数 | [fly_ruler_std.libs.linear_system.canonical](canonical.md) |
| [`controllability_matrix`](analysis.md#controllability_matrix) | 函数 | [fly_ruler_std.libs.linear_system.analysis](analysis.md) |
| [`observability_matrix`](analysis.md#observability_matrix) | 函数 | [fly_ruler_std.libs.linear_system.analysis](analysis.md) |
| [`is_controllable`](analysis.md#is_controllable) | 函数 | [fly_ruler_std.libs.linear_system.analysis](analysis.md) |
| [`is_observable`](analysis.md#is_observable) | 函数 | [fly_ruler_std.libs.linear_system.analysis](analysis.md) |
| [`is_stabilizable`](analysis.md#is_stabilizable) | 函数 | [fly_ruler_std.libs.linear_system.analysis](analysis.md) |
| [`is_detectable`](analysis.md#is_detectable) | 函数 | [fly_ruler_std.libs.linear_system.analysis](analysis.md) |
| [`is_stable`](analysis.md#is_stable) | 函数 | [fly_ruler_std.libs.linear_system.analysis](analysis.md) |
| [`poles`](analysis.md#poles) | 函数 | [fly_ruler_std.libs.linear_system.analysis](analysis.md) |
| [`zeros`](analysis.md#zeros) | 函数 | [fly_ruler_std.libs.linear_system.analysis](analysis.md) |
| [`dc_gain`](analysis.md#dc_gain) | 函数 | [fly_ruler_std.libs.linear_system.analysis](analysis.md) |
| [`stability_margins`](analysis.md#stability_margins) | 函数 | [fly_ruler_std.libs.linear_system.analysis](analysis.md) |
| [`gramian_controllability`](analysis.md#gramian_controllability) | 函数 | [fly_ruler_std.libs.linear_system.analysis](analysis.md) |
| [`gramian_observability`](analysis.md#gramian_observability) | 函数 | [fly_ruler_std.libs.linear_system.analysis](analysis.md) |
| [`lqr`](design.md#lqr) | 函数 | [fly_ruler_std.libs.linear_system.design](design.md) |
| [`solve_continuous_are`](design.md#solve_continuous_are) | 函数 | [fly_ruler_std.libs.linear_system.design](design.md) |
| [`solve_continuous_lyapunov`](design.md#solve_continuous_lyapunov) | 函数 | [fly_ruler_std.libs.linear_system.design](design.md) |
| [`solve_discrete_lyapunov`](design.md#solve_discrete_lyapunov) | 函数 | [fly_ruler_std.libs.linear_system.design](design.md) |
| [`acker`](design.md#acker) | 函数 | [fly_ruler_std.libs.linear_system.design](design.md) |
| [`place`](design.md#place) | 函数 | [fly_ruler_std.libs.linear_system.design](design.md) |
| [`c2d`](design.md#c2d) | 函数 | [fly_ruler_std.libs.linear_system.design](design.md) |
| [`d2c`](design.md#d2c) | 函数 | [fly_ruler_std.libs.linear_system.design](design.md) |
| [`similarity_transform`](transform.md#similarity_transform) | 函数 | [fly_ruler_std.libs.linear_system.transform](transform.md) |
| [`balreal`](transform.md#balreal) | 函数 | [fly_ruler_std.libs.linear_system.transform](transform.md) |
