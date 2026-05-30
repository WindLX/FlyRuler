# API 参考

FlyRuler 的公开接口分为三层：

- **Core Python API** — `fly_ruler_core` 和 `_core` 的 Python 接口
- **Std Python API** — `fly_ruler_std` 的公开类和函数
- **Env Python API** — `fly_ruler_env` 的 RL 环境接口
- **Plot HTTP API** — `fly_ruler_plot` 的本地 HTTP 接口
- **Graph HTTP API** — `fly_ruler_graph` 的本地 HTTP 接口

## Core Python API

| 模块                        | 主要类/函数                                                                                                                                                     |
| --------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `fly_ruler_core`            | `Compiler`, `CompilerSpec`, `CompiledModel`                                                                                                                     |
| `fly_ruler_core.core`       | `System`, `Block`, `BlockConfig`, `SymbolGroup`, `OutputSpec`                                                                                                   |
| `fly_ruler_core.integrator` | `EulerIntegrator`, `MidpointIntegrator`, `HeunIntegrator`, `BogackiShampineIntegrator`, `RK4Integrator`, `DormandPrince5Integrator`, `DormandPrince8Integrator` |

详见 [Core Python API](/api/core-api)。

## Std Python API

| 模块                     | 主要类/函数                                                                      |
| ------------------------ | -------------------------------------------------------------------------------- |
| `fly_ruler_std.blocks`   | 全部 18 个 Block 类                                                              |
| `fly_ruler_std.libs`     | `Atmosphere`, `CoordinateTransformer`, `Quaternion`, `lqr`, 等                   |
| `fly_ruler_std.runtime`  | `Recorder`, `TrimSolver`, `TrimSpec`, `LinearizationSolver`, `LinearizationSpec` |
| `fly_ruler_std.backends` | `NumpyBackend`, `CasADiBackend`, `JAXBackend`                                    |
| `fly_ruler_std.codegen`  | `codegen`, `CodegenConfig`, `NativeCompiledModel`                                |

详见 [Std Python API](/api/std-api)。

## Env Python API

`fly_ruler_env` 面向 RL 训练的无状态环境接口。

| 类                    | 说明                                                                   |
| --------------------- | ---------------------------------------------------------------------- |
| `State`               | 环境状态容器（`step_count`, `t`, `x`, `xd`, `p`, `u`, `y`, `monitor`） |
| `NumpyEnv`            | NumPy 后端单环境                                                       |
| `CasADiEnv`           | CasADi 后端单环境，自动 codegen 为原生 C++                             |
| `JaxEnv`              | JAX 后端单环境，兼容 `jax.jit` / `jax.vmap`                            |
| `CasADiVectorizedEnv` | CasADi 向量化环境，codegen + OpenMP 批量执行                           |
| `JaxVectorizedEnv`    | JAX 向量化环境，`jax.vmap` 实现                                        |

详见 [Env Python API](/api/env-api)。

## Plot HTTP API

本地 HTTP 接口，完整文档见 [Plot HTTP API](/api/plot-api)。

## Graph HTTP API

本地 HTTP 接口，完整文档见 [Graph HTTP API](/api/graph-api)。

## 相关页面

- [用户手册](/guide/)
- [开发者手册](/dev/)
