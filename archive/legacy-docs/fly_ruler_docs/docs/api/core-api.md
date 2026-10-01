# Core API

`fly_ruler_core` 是 Signal-first 建模与编译 API。Python 负责声明 SystemIR，Rust 负责拓扑、路由、布局、调度和诊断；用户不继承 `Block` 或 `System` 基类。

## 声明与组合

| API | 用途 |
| --- | --- |
| `@fr.block` / `@fr.system` | 声明可复用 Block 和顶层系统 |
| `fr.input` / `fr.state` / `fr.dstate` / `fr.param` | 声明输入、连续状态、离散状态和参数 |
| `fr.output` / `fr.export` / `fr.effects` | 声明 Block 输出、根输出和 probe/effect |
| `fr.dynamics` / `fr.next_step` / `fr.constrain` | 声明连续动力学、离散更新和积分后约束 |
| `fr.connect(src, dst)` 或 `src >> dst` | 连接端口 |
| `fr.jacobian(output=..., wrt=...)` | 在 System 层声明自动切空间 Jacobian，并返回普通矩阵 Signal |
| `fr.math` / `fr.resource` | 构建可追踪数学表达式和资源插值器 |

`fr.math` 的 `abs/norm/sqrt/clip/atan2` 保持精确数学语义。需要在零点或切换附近获得有限导数时，显式使用 `smooth_abs`、`smooth_norm`、`smooth_positive`、`smooth_clip`、`regularized_divide` 或 `smooth_sqrt`；所有 `epsilon` 都必须是正且有限的编译期标量，并使用对应物理量的单位。完整公式和选择原则见[可微建模与奇异点](/guide/differentiable-modeling)。

Operation 不会通过名称自动映射到任意 backend API。编译前 capability validation 会拒绝没有经过审查的 operation；`solve/stack/二维索引/Hadamard` 的 shape 与 lowering 规则，以及 CasADi SX 的明确限制见 [Codegen 架构](/dev/core/codegen)。`fr.math.split()` 是 authoring convenience：构图期返回固定 tuple，并静态展开为 typed `getitem` slices，持久 IR 中不存在多输出 `split` operation。

Block 实例必须有明确名称，例如 `plant = StateSpace(..., name="plant")`。状态、参数和结果应使用完整路径；`VariableView.build()` 接受能够唯一解析的路径或名称，读取结果时返回对外名称映射。

`fr.jacobian()` 只能在 `@fr.system` 内调用，且 `output/wrt` 必须是当前系统可见的 Float 物理 Signal。Euclidean 信号按 storage coordinates 求导；Quaternion 与 RotationMatrix SO3 信号自动使用 3 维 body/right-trivialized tangent coordinates。JAX 使用 forward-mode AD，CasADi 使用 symbolic Jacobian，NumPy 明确不支持且不会退回有限差分。完整数学定义、代数环语义和 Controller 示例见 [System 级自动流形 Jacobian](/guide/system-jacobian)。

## 编译与单步执行

backend 是 `CompilerSpec` 的对象字段，`compile()` 只接收 builder。默认 backend 为 `fr.backends.numpy`；可选值还包括 `fr.backends.casadi` 与 `fr.backends.jax`。

<<< @/snippets/core_minimal.py

`CompiledModel` 提供 `continuous_fn(t, x, xd, u, p)`、`discrete_fn(t, x, xd, u, p)` 和 `constrain_fn(t, x, xd, u, p)`。离散函数始终执行单步积分并返回 `(x_next, xd_next, y, effects)`；多步 rollout 由用户 loop 或 std runtime 组织。`model.n_e` 是 flat effects ABI 的长度并始终等于 `model.effects.total_size`；生成 Python 源码导出 `_N_E`，native/C++/PX4 wrapper 导出 `N_E`。

`x`、`xdot`、`xd`、`u`、`p`、`y`、`effects` 都是 `VariableView`。`model.p.default()` 读取完整默认参数向量，`model.p.build({...})` 覆盖指定参数。

## 积分、SO3 与布局

`CompilerSpec` 关键字段：

```python
fr.CompilerSpec(
    backend=fr.backends.numpy,
    integrator="rk4",
    so3_integrator="rkmk",  # 或 "projected"
    dt=0.01,
    verbosity="summary",
)
```

SO3 的 storage representation 由 shape 唯一决定：`fr.state("quat", (4,), manifold="SO3")` 是 scalar-first quaternion，`fr.state("rotation_matrix", (3, 3), manifold="SO3")` 是 row-major rotation matrix；`(9,)` 不会被解释为矩阵表示。`rkmk` 是默认策略并使用 representation-specific 右乘指数映射；`projected` 对 quaternion 做单位范数投影，对 rotation matrix 做 modified Gram–Schmidt 投影。两种表示都输出 3 维 body/right-trivialized tangent derivative。

`model.plan.layout.manifold_segments_plan` 是唯一的流形布局接口。每个 typed segment 提供 `path`、`manifold`、`representation`、storage/tangent slices 与 `storage_shape`；旧的索引字典接口已删除。

std TrimSolver 会根据 `manifold_segments_plan` 自动约束 quaternion 单位范数或 rotation matrix 的右手正交性，并为未指定的 SO3 状态提供 identity 初值；它仍直接以 storage coordinates 作为 NLP 变量，不会自动构造三维最小旋转坐标。LinearizationSolver 同样使用 storage coordinates 与 tangent derivatives，因此姿态子块可能是非方阵的 `3×4` 或 `3×9`。详见 [TrimSolver](/guide/runtime/trim-solver)。

默认情况下，编译器把源码、必要的 assets、压缩 plan 和 layout Markdown 写入 `build/flyruler`。`cache_policy="off"` 可显式使用纯内存模式；`Compiler.load_artifact(path)` 可从精确 manifest 恢复模型。源码和布局通过 `model.artifact.file(ArtifactFile.BACKEND_SOURCE)` 与 `model.artifact.file(ArtifactFile.LAYOUT)` 获取；layout 覆盖 `x/xdot/xd/u/p/y/effects` 七个空间及各自完整路径和 slice。

`verbosity="quiet" | "summary" | "detailed" | "debug"` 控制终端编译进度，默认 `quiet`；`color=True` 默认使用 Rich 彩色渲染，传 `False` 可强制纯文本。结构化 `CompilationReport` 始终保存在 `model.compilation_report`；native 与 project codegen 使用各自 spec 的同名字段，并在返回对象上保存第二阶段 report。详细阶段和 CMake 失败行为见[编译器](/dev/core/compiler)与[Codegen 架构](/dev/core/codegen)。

## CasADi Native 与工程导出

安装 `fly-ruler-core[casadi]` 后，`fly_ruler_core.codegen` 同时提供 CasADi backend、pybind11 native module、通用 C++ project 与 PX4 external module 导出：

```python
from pathlib import Path

from fly_ruler_core.codegen import CppProjectCodegenSpec, NativeCodegenSpec, codegen

native = codegen(casadi_model, NativeCodegenSpec(verbosity="detailed"))
project = codegen(
    casadi_model,
    CppProjectCodegenSpec(output_dir=Path("generated/controller")),
)
```

不存在单独的 `native` extra。详细缓存层级见[编译产物与缓存](/dev/core/artifacts)。

JAX 的 platform、allocator 和 GPU 预分配属于进程级 runtime policy，必须在导入 JAX 前通过 `configure_jax_runtime(JaxRuntimePolicy(...))` 显式配置，不能放入 `CompilerSpec`。安装 extra、数组只读语义和推荐执行路径见 [JAX Runtime](/dev/core/jax-runtime)。

## Artifact 与资源

SystemIR、plan、backend source、layout 和 assets 统一属于编译 artifact，不再提供独立 serializer API。`system_ir.json` 是不含完整表达式和大数组的轻量拓扑；Graph 通过 artifact manifest 定位它。

## Public Types

核心公开类型包括 `Compiler`、`CompilerSpec`、`CompiledModel`、`Artifact`、`ArtifactFile`、`ArtifactCachePolicy`、`CompilationVerbosity`、`CompilationEvent`、`CompilationReport`、`Backend`、`NumpyArray`、`JaxArray`、`CasadiArray`、`Signal`、`BlockHandle`、`SubsystemHandle`、`VariableInfo`、`VariableView`、`SO3Integrator`、`SO3Representation`、`MathNamespace` 和 `ResourceNamespace`。`ArtifactStore` 与 payload registry 是内部编译基础设施，不属于稳定公共 API。

相关页面：[系统搭建](/guide/system-building)、[编译器](/dev/core/compiler)、[Codegen 架构](/dev/core/codegen)、[建模约定](/guide/conventions)。
