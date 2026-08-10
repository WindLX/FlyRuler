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
        cache_policy="reuse",
        verbosity="detailed",
        color=True,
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
| `verbosity` | `CompilationVerbosity` | `quiet`、`summary`、`detailed` 或 `debug`；默认 `quiet` |
| `color` | `bool` | 是否使用 Rich 彩色终端渲染；默认 `True` |

backend 不是字符串，也不作为 `compile()` 的第二参数传入。非法模型输入返回结构化 compiler diagnostic，而不是 Python 侧猜测或静默 fallback。

## 产物与执行

`CompiledModel` 的公开执行函数：

| API | 语义 |
| --- | --- |
| `continuous_fn(t, x, xd, u, p)` | 返回 `(xdot, xd_next, y, effects)` |
| `discrete_fn(t, x, xd, u, p)` | 执行一次积分，返回 `(x_next, xd_next, y, effects)` |
| `constrain_fn(t, x, xd, u, p)` | 返回应用 `fr.constrain()` 后的连续状态 |
| `x/xdot/xd/u/p/y/effects` | `VariableView`，用于布局、build 与 read |
| `n_x/n_xdot/n_xd/n_u/n_p/n_y/n_e` | 平坦 ABI 向量维度；`n_e == effects.total_size` |
| `artifact.file(ArtifactFile.LAYOUT)` | 获取可脱离建模源码使用的向量布局文档 |

多步 rollout 不属于 core API：由用户循环、`fly_ruler_std.runtime.loop`、JAX `scan` 或控制器调度层组织。

## 编译进度、诊断与统计

FlyRuler 作为库默认不向终端输出内容。大型模型需要交互反馈时显式设置 `verbosity`：

```python
model = fr.Compiler(
    fr.CompilerSpec(
        backend=fr.backends.casadi,
        integrator="rk4",
        verbosity="detailed",
    )
).compile(builder)
```

四个级别具有稳定语义：

| 级别 | 终端内容 |
| --- | --- |
| `quiet` | 不输出；仍保留结构化 report |
| `summary` | backend cache hit/miss、失败和总耗时/布局维度 |
| `detailed` | identity/lock、plan cache、Rust compiler、backend lowering、CasADi Function、artifact 发布及各阶段耗时 |
| `debug` | 再增加 content key、lock path 等可复现细节 |

终端进度写入 stderr，不污染用户把 stdout 用作 CSV、JSON 或仿真数据流的程序。`color=True` 使用 Rich 风格区分 cache hit、miss、warning 和 failure，并只在输出流是终端时产生 ANSI；日志重定向仍为纯文本。需要完全绕过 Rich 或进行严格字符串日志处理时传 `color=False`。典型 cold compile 输出如下：

```text
FlyRuler compile: Root [casadi]
  backend      cache_miss  build/flyruler/Root/.../backends/casadi/...
  lock         completed     82 us
  plan         cache_miss     14 us
  rust         completed   126.0 ms  blocks=12
  backend      completed   842.0 ms  source_bytes=2189431
  casadi       completed   391.0 ms  continuous/constrain/discrete functions
  artifact     completed    44.0 ms  build/flyruler/Root/...
  total        completed     1.43 s  x=25 xdot=24 xd=0 u=29 p=33 y=76 e=14 cache=miss
```

每次调用无论 verbosity 都会产生不可变 `CompilationReport`：

```python
report = model.compilation_report
assert report is not None
print(report.operation, report.target, report.total_seconds)
for event in report.events:
    print(event.stage, event.status, event.elapsed_seconds, event.details)
```

`CompilationEvent` 记录已经完成的事实，不是 artifact 内容。wall time、日志路径和本机命令不会进入 content key 或压缩 Rust plan，因此启用进度不会使相同模型产生不同缓存键。Rust 阶段时间是完整 PyO3 compiler call 的 wall time；backend、CasADi 和外部 toolchain 各自在 Python 边界独立计时。

## 资源、payload 与 JSON

插值表和大参数默认值在超过阈值时进入内部 payload registry。落盘编译在 system artifact 中只生成一次 `assets.npz`，backend 通过 plan → system manifest 依赖链定位它；内存编译直接注入 payload。内部 ArtifactStore 生成不含完整表达式与大数组的轻量 `system_ir.json`，Graph 通过 artifact manifest 加载它。

system artifact 保存共享 assets；backend artifact 保存源码和 layout Markdown，并通过 manifest dependency 引用 system。layout 文件描述 `x`、`xdot`、`xd`、`u`、`p`、`y`、`effects` 的 slice、路径、单位、manifold、representation 和默认值摘要；生成模块同时导出 `_N_X/_N_XDOT/_N_XD/_N_U/_N_P/_N_Y/_N_E`，其中 `_N_E` 是 effects 平坦向量长度。Quaternion 标为 scalar-first，RotationMatrix 标为 row-major，供只持有生成代码的用户正确构造与读取全部 ABI 向量。

缓存目录结构、精确恢复和 native 构建产物见[编译产物与缓存](/dev/core/artifacts)。

## 结构与 SO3

Rust 分析顺序为 deferred query resolution → validate → materialize → route → layout → schedule → plan → artifact。System 级 Jacobian 在完整递归 SystemIR 建立后解析：compiler 从 output 反向展开 Block expression 与跨 subsystem routing，以 wrt 为微分 cut point，再把其它 operating-point leaf 建成 synthetic Jacobian Block 的显式输入。这样普通 scheduler 能看到真实依赖并检测 Controller/Jacobian feedback loop；详细数学语义见 [System Jacobian](/guide/system-jacobian)。

当前 Phase 2 调度粒度是 Block；在同一个 Block 中混合“反馈前的派生量”和“依赖反馈的主计算”可能造成保守的代数环诊断，应在 system 层或独立 Block 明确反馈边界。

`so3_integrator="rkmk"` 对 quaternion 与 rotation matrix 分别使用右乘指数映射，适合精度敏感的姿态积分；`"projected"` 做普通 tableau 欧氏更新后分别使用单位范数或 modified Gram–Schmidt 投影。两者都接受模型给出的 3 维 SO3 tangent derivative，并只从 typed `manifold_segments_plan` 读取 representation 与 slices。

相关页面：[Core API](/api/core-api)、[Codegen 架构](/dev/core/codegen)、[JAX Runtime](/dev/core/jax-runtime)、[拓扑模型](/dev/core/model)、[分析管线](/dev/core/analysis)、[Graph 工具](/guide/graph)。
