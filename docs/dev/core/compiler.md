# 编译器

`Compiler` 接收 `@fr.system` 返回的 `PyIrBuilder`，调用 Rust 分析管线生成 path-keyed `PyCompiledPlan`，再由 Python backend 生成 `CompiledModel`。它负责建模语义、拓扑、路由、布局、调度和诊断；NumPy、CasADi、JAX 负责数值表达式执行。

## CompilerSpec

```python
from pathlib import Path

import fly_ruler_core as fr

model = fr.Compiler(
    fr.CompilerSpec(
        backend=fr.backends.numpy,
        integrator="rk4",
        so3_integrator="rkmk",
        dt=0.01,
        artifact_dir=Path("build/flyruler"),
    )
).compile(builder)
```

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `backend` | `Backend` | `fr.backends.numpy`、`fr.backends.casadi` 或 `fr.backends.jax` |
| `integrator` | `str \| None` | 单步积分 tableau；未设置时默认 Euler |
| `so3_integrator` | `SO3Integrator` | `"rkmk"`（默认几何积分）或 `"projected"`（storage-space 更新后投影） |
| `dt` | `float` | `discrete_fn` 的固定单步长度 |
| `artifact_dir` | `Path` | 持久编译产物根目录，默认 `build/flyruler` |
| `cache_policy` | `ArtifactCachePolicy` | `reuse`、`rebuild`、`readonly` 或 `off` |

backend 不是字符串，也不作为 `compile()` 的第二参数传入。非法模型输入返回结构化 compiler diagnostic，而不是 Python 侧猜测或静默 fallback。

## 产物与执行

`CompiledModel` 的公开执行函数：

| API | 语义 |
| --- | --- |
| `continuous_fn(t, x, xd, u, p)` | 返回 `(xdot, xd_next, y, effects)` |
| `discrete_fn(t, x, xd, u, p)` | 执行一次积分，返回 `(x_next, xd_next, y, effects)` |
| `constrain_fn(t, x, xd, u, p)` | 返回应用 `fr.constrain()` 后的连续状态 |
| `x/xdot/xd/u/p/y/effects` | `VariableView`，用于布局、build 与 read |
| `artifact.file(ArtifactFile.LAYOUT)` | 获取可脱离建模源码使用的向量布局文档 |

多步 rollout 不属于 core API：由用户循环、`fly_ruler_std.runtime.loop`、JAX `scan` 或控制器调度层组织。

## 资源、payload 与 JSON

插值表和大参数默认值在超过阈值时进入内部 payload registry。落盘编译在 system artifact 中只生成一次 `assets.npz`，backend 通过 plan → system manifest 依赖链定位它；内存编译直接注入 payload。内部 ArtifactStore 生成不含完整表达式与大数组的轻量 `system_ir.json`，Graph 通过 artifact manifest 加载它。

system artifact 保存共享 assets；backend artifact 保存源码和 layout Markdown，并通过 manifest dependency 引用 system。layout 文件描述 `x`、`xdot`、`xd`、`u`、`p`、`y` 的 slice、路径、单位、manifold、representation 和默认值摘要；Quaternion 标为 scalar-first，RotationMatrix 标为 row-major，供只持有生成代码的用户正确构造向量。

缓存目录结构、精确恢复和 native 构建产物见[编译产物与缓存](/dev/core/artifacts)。

## 结构与 SO3

Rust 分析顺序为 validate → materialize → route → layout → schedule → plan → artifact。当前 Phase 2 调度粒度是 Block；在同一个 Block 中混合“反馈前的派生量”和“依赖反馈的主计算”可能造成保守的代数环诊断，应在 system 层或独立 Block 明确反馈边界。

`so3_integrator="rkmk"` 对 quaternion 与 rotation matrix 分别使用右乘指数映射，适合精度敏感的姿态积分；`"projected"` 做普通 tableau 欧氏更新后分别使用单位范数或 modified Gram–Schmidt 投影。两者都接受模型给出的 3 维 SO3 tangent derivative，并只从 typed `manifold_segments_plan` 读取 representation 与 slices。

相关页面：[Core API](/api/core-api)、[Codegen 架构](/dev/core/codegen)、[JAX Runtime](/dev/core/jax-runtime)、[拓扑模型](/dev/core/model)、[分析管线](/dev/core/analysis)、[Graph 工具](/guide/graph)。
