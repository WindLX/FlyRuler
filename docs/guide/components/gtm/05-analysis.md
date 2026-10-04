# 配平、线性化与后端对比

配平与线性化都要求 CasADi 后端，工作点、约束与参数覆盖用完整路径给出。这一章说明 `TrimSpec` 与 `LinearizationSpec` 的组成、后端对比的做法，以及产物检查。

## 配平

`trim_linearize.py` 求解一个部分配平工作点：固定刚体的位置、速度、姿态与角速度，让三个舵面位置、发动机二阶滞后的两个状态与八个 Dryden 状态收敛到零导数。这样示例既确定又快速，但仍走完整的 `TrimSolver` 路径：

<<< @/../models/fr_gtm/examples/trim_linearize.py#05-analysis-1

`TrimSpec` 用完整路径描述约束；示例用到下面这些字段，此外还有输出固定值、范围约束、目标权重与求解器选项：

| 字段 | 作用 |
| --- | --- |
| `param_value` | 参数覆盖，示例直接用 `model.p.read(model.p.default(), by="path")` 的默认值 |
| `state_value` | 被固定的状态，示例固定刚体的位置、速度、四元数与角速度 |
| `input_value` | 输入，示例给升降舵 0 度与 40% 油门指令 |
| `state_derivative` | 要求导数为零的状态，示例约束三个舵面位置、发动机滞后两个状态与八个 Dryden 状态 |
| `initial_guess` | 初值猜测，工作点附近的取值能显著影响收敛；示例把滞后状态取成 40% 的配平值 |

求解后用 `trim.success` 判断结果，失败时 `trim.stats` 给出迭代统计；示例还统计被约束状态的最大 `|xdot|`：

<<< @/../models/fr_gtm/examples/trim_linearize.py#05-analysis-2

## 线性化

线性化的操作点直接取自配平结果，`x_op` 与 `u_op` 是路径到值的字典，`x_keys`、`u_keys`、`y_keys` 决定 A、B、C、D 的行列顺序：

<<< @/../models/fr_gtm/examples/trim_linearize.py#05-analysis-3

示例只取速度、角速度、三个舵面与发动机滞后状态这四个状态路径，加一个输入路径，`y_keys` 用 `Root::clean_y` 保持 21 通道布局。返回结果的 `A`、`B`、`C`、`D` 形状由键的数量与观测布局决定。

## 后端对比

四种后端共享同一段声明，差异来自 lowering 与浮点求和顺序。`backend_compare.py` 用同一次求值对比 NumPy、CasADi 与可选的 JAX，打印编译耗时以及相对 NumPy 的 `max|xdot|` 与 `max|y|`：

<<< @/../models/fr_gtm/examples/backend_compare.py#05-analysis-2

`backend_compare.py` 为高精度后端比较显式配置 CPU 与 float64：

<<< @/../models/fr_gtm/examples/backend_compare.py#05-analysis-1

native 后端在另外两个示例里出现：`ground_operations.py` 用 `compiler.convert(symbolic, target=fr.targets.NativeTarget())` 把 CasADi 符号结果转成 C++ 扩展，`benchmark_jax_compile.py` 单独度量 JAX 的跟踪、lower 与编译耗时，结果写进 `build/jax_compile_benchmark.json`。

产物检查用 `inspect_model.py`：`model.artifact.path` 给产物目录，`artifact.file(fr.ArtifactFile.SYSTEM_IR / BACKEND_SOURCE / LAYOUT)` 给拓扑、生成源码与布局文件，`artifact.cache_hit` 说明是否命中缓存。

## 产物与示例

| 命令 | 产物或输出 |
| --- | --- |
| `just example-trim` | 部分配平的约束误差与 A、B、C、D 形状 |
| `just example-backends` | 三个后端的编译耗时与相对 NumPy 的偏差 |
| `just example-ground takeoff --backend native` | C++/pybind11 扩展缓存与地面场景记录 |
| `just benchmark-jax-compile` | `models/fr_gtm/build/jax_compile_benchmark.json` |
| `just example-inspect` | 产物路径、缓存命中与完整路径清单 |

## 这一章用到的 API

- [`fly_ruler_std.runtime.trim.TrimSolver`](/api/std/runtime/trim/index)：配平求解与统计
- [`fly_ruler_std.runtime.trim.TrimSpec`](/api/std/runtime/trim/index)：固定值、导数目标与初猜的写法
- [`fly_ruler_std.runtime.linearize.LinearizationSolver`](/api/std/runtime/linearize/index)：A、B、C、D 的求解
- [`fly_ruler_std.runtime.linearize.LinearizationSpec`](/api/std/runtime/linearize/index)：操作点与键
- [`fly_ruler_core.JaxRuntimePolicy`](/api/core/jax_runtime)：JAX 平台、预分配与 x64 开关
- [`fly_ruler_core.ArtifactFile`](/api/core/artifacts/index)：产物文件的枚举

## 边界与常见坑

| 边界 | 说明 |
| --- | --- |
| 两个求解器只支持 CasADi | 用 `target=fr.targets.numpy` 编译的模型不能配平或线性化 |
| 路径写错抛 `KeyError` | `TrimSpec`、`LinearizationSpec` 里的路径先经 `model.x.keys` 与 `model.u.keys` 核对 |
| 初始猜测影响收敛 | 八个 Dryden 状态、三个舵面位置与发动机滞后状态要一起猜，离工作点太远会不收敛 |
| 键的顺序决定矩阵布局 | `x_keys`、`u_keys`、`y_keys` 的顺序与 A、B、C、D 的行列一一对应 |
| 后端偏差超出预期 | 对比时用同一初值与 `dt`；JAX 默认 float32，若参考要求 float64 则在首次导入前显式启用 x64 |
| native 首次编译慢 | 首次生成并缓存 C++ 扩展，后续运行复用缓存 |

## 相关页面

- [初值、输入与参数](/guide/components/gtm/02-state-input)：操作点的构造
- [地面运行、风与扰动](/guide/components/gtm/04-scenarios)：带扰动的场景
- [core 后端与代码生成](/dev/components/core/04-backends-codegen)：四种后端在编译层的差异
- [gtm 实现](/dev/components/gtm/03-verification)：配平与线性化的回归覆盖
