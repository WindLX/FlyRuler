# 封装环境接口

`fly_ruler_std.runtime.env` 将编译后的 FlyRuler 模型包装为标准的 `reset` / `step` 环境接口，方便接入强化学习训练、策略评估或外部控制框架。环境包装器专注状态步进与向量化，不绑定特定 RL 算法或 Gym 注册表。

对应示例：`packages/fly_ruler/examples/std/env.py`。

## NumPy 单环境与基本用法

将编译后的 NumPy `RuntimeInstance` 传给 `NumpyEnv`，即可使用 `reset()` 与 `step(state, u)` 推进仿真：

<<< @/../packages/fly_ruler/examples/std/env.py#08-env-1-model

### 重置初值与附加数据

调用 `reset()` 时，连续/离散状态默认取模型 `x.build()` / `xd.build()`，参数取 `p.default()`，输入默认全零。你也可以显式覆盖初值或参数，并通过 `custom_data` 携带模型外的自定义状态（会在后续 `step` 中原样传递）：

<<< @/../packages/fly_ruler/examples/std/env.py#08-env-2-reset

### 推进一步

`step(state, u)` 接收当前 `State` 与控制输入 `u`，返回一个全新的冻结 `State` 对象与 `info` 字典（`info["effects"]` 包含本步派生量）：

<<< @/../packages/fly_ruler/examples/std/env.py#08-env-3-step

::: tip `State` 的不可变性与 `custom_data`

`State` 是冻结的 dataclass，每次 `step` 都会返回新实例，因此循环中务必接住返回值。若 `custom_data` 中包含可变容器，环境会沿用同一引用，由调用方负责其读写管理。

:::

## JAX 加速与批量向量化环境

将 JAX 模型包装为 `JaxEnv` 后，可直接配合 `jax.jit` 使用；需要并行推进多个相同模型时，使用 `JaxVectorizedEnv`（固定批大小 `B`，状态与输入形状为 `(B, n)`，即使 `B=1` 也保留批次轴）：

<<< @/../packages/fly_ruler/examples/std/env.py#08-env-4-batch-jax

::: tip 精度提醒

JAX 环境默认沿用 JAX 的 `float32` 精度；需要 `float64` 时请在构建模型与环境前按[选择数值后端](/guide/concepts/compilation)显式开启 `x64`。

:::

## CasADi 转 Native 执行

如果你持有 CasADi 模型并希望以原生 C++/NumPy 速度执行（包括多轨迹并行），可使用 `CasADiEnv` 或 `CasADiVectorizedEnv`（批量版依赖本机 C++ 工具链）：

<<< @/../packages/fly_ruler/examples/std/env.py#08-env-5-batch-casadi

## 如何选择合适的环境包装器

| 使用场景 | 推荐环境 | 运行前提 |
| --- | --- | --- |
| 本地调试与控制逻辑验证 | `NumpyEnv` | 无额外依赖，返回 NumPy 数组 |
| `jax.jit` 加速或与 JAX 训练流集成 | `JaxEnv` | 需安装 `fly-ruler[jax]` |
| 大批量并行 rollout | `JaxVectorizedEnv` / `CasADiVectorizedEnv` | 固定批大小 `B`，`t` 与 `step_count` 为标量 |
| CasADi 模型高性能原生步进 | `CasADiEnv` / `CasADiVectorizedEnv` | 批量执行需本机 C++ 工具链 |

## 下一步

- [环境接口 API](/api/std/runtime/env/)：`State`、`NumpyEnv`、`JaxVectorizedEnv` 等完整签名
- [运行与变量视图](/guide/runtime/run)：了解底层变量布局与 `BatchModel`
- [安装指南](/start/installation#可选后端)：启用 JAX 与 GPU 后端支持
