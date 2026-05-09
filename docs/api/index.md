# API 参考

FlyRuler 的公开接口分为三层：

- **Core Python API** — `fly_ruler_core` 和 `_core` 的 Python 接口
- **Std Python API** — `fly_ruler_std` 的公开类和函数
- **Plot HTTP API** — `fly_ruler_plot` 的本地 HTTP 接口

## Core Python API

| 模块                        | 主要类/函数                                                      |
| --------------------------- | ---------------------------------------------------------------- |
| `fly_ruler_core`            | `Compiler`, `CompilerSpec`, `CompiledModel`                      |
| `fly_ruler_core.core`       | `System`, `Block`, `BlockConfig`, `SymbolGroup`, `ForwardResult` |
| `fly_ruler_core.integrator` | `EulerIntegrator`, `MidpointIntegrator`, `RK4Integrator`         |

详见 [Core Python API](/api/core-api)。

## Std Python API

| 模块                     | 主要类/函数                                                                      |
| ------------------------ | -------------------------------------------------------------------------------- |
| `fly_ruler_std.blocks`   | 全部 18 个 Block 类                                                              |
| `fly_ruler_std.libs`     | `Atmosphere`, `CoordinateTransformer`, `Quaternion`, `lqr`, 等                   |
| `fly_ruler_std.runtime`  | `Recorder`, `TrimSolver`, `TrimSpec`, `LinearizationSolver`, `LinearizationSpec` |
| `fly_ruler_std.backends` | `NumpyBackend`, `CasADiBackend`, `JAXBackend`                                    |

详见 [Std Python API](/api/std-api)。

## Plot HTTP API

本地 HTTP 接口，完整文档见 [Plot HTTP API](/api/plot-api)。

## 相关页面

- [用户手册](/guide/)
- [开发者手册](/dev/)
