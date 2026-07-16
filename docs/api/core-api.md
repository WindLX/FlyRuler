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
| `fr.math` / `fr.resource` | 构建可追踪数学表达式和资源插值器 |

Block 实例必须有明确名称，例如 `plant = StateSpace(..., name="plant")`。状态、参数和结果应使用完整路径；`VariableView.build()` 接受能够唯一解析的路径或名称，读取结果时返回对外名称映射。

## 编译与单步执行

backend 是 `CompilerSpec` 的对象字段，`compile()` 只接收 builder。默认 backend 为 `fr.backends.numpy`；可选值还包括 `fr.backends.casadi` 与 `fr.backends.jax`。

<<< @/snippets/core_minimal.py

`CompiledModel` 提供 `continuous_fn(t, x, xd, u, p)`、`discrete_fn(t, x, xd, u, p)` 和 `constrain_fn(t, x, xd, u, p)`。离散函数始终执行单步积分并返回 `(x_next, xd_next, y, effects)`；多步 rollout 由用户 loop 或 std runtime 组织。

`x`、`xdot`、`xd`、`u`、`p`、`y`、`effects` 都是 `VariableView`。`model.p.default()` 读取完整默认参数向量，`model.p.build({...})` 覆盖指定参数。

## 积分、SO3 与布局

`CompilerSpec` 关键字段：

```python
fr.CompilerSpec(
    backend=fr.backends.numpy,
    integrator="rk4",
    so3_integrator="rkmk",  # 或 "projected"
    dt=0.01,
    output_dir="generated",
)
```

SO3 的 storage representation 由 shape 唯一决定：`fr.state("quat", (4,), manifold="SO3")` 是 scalar-first quaternion，`fr.state("rotation_matrix", (3, 3), manifold="SO3")` 是 row-major rotation matrix；`(9,)` 不会被解释为矩阵表示。`rkmk` 是默认策略并使用 representation-specific 右乘指数映射；`projected` 对 quaternion 做单位范数投影，对 rotation matrix 做 modified Gram–Schmidt 投影。两种表示都输出 3 维 body/right-trivialized tangent derivative。

`model.plan.layout.manifold_segments_plan` 是唯一的流形布局接口。每个 typed segment 提供 `path`、`manifold`、`representation`、storage/tangent slices 与 `storage_shape`；旧的索引字典接口已删除。

当前 std trim/linearize 仍直接使用 storage coordinates 与 tangent derivatives，不会自动构造最小 SO3 perturbation coordinates。因此包含 quaternion 或 rotation matrix 的线性化可能得到非方阵的姿态子块（分别是 `3×4` 或 `3×9`），trim 初值也必须由用户提供合法 SO3 storage；这次 representation 扩展不改变该限制。

指定 `output_dir` 时，编译器会生成源码、必要的 `<model>_<backend>_assets.npz` 和 `<model>_<backend>_layout.md`。也可显式调用 `model.export_layout_markdown()`，让只拿到生成模型的用户正确配置 `x/xd/u/p/y` 向量。

## System JSON 与资源

`fr.dump_system()` 和 `fr.dump_system_to_file()` 默认导出轻量拓扑 JSON。`payloads` 可选 `"external"`、`"metadata"` 或 `"inline"`；默认 `external`，大于阈值的 resource table 和参数默认值只保留 asset 引用与摘要。Graph 面向该轻量 JSON 浏览结构，而不是完整表达式 DAG。

## Public Types

核心公开类型包括 `Compiler`、`CompilerSpec`、`CompiledModel`、`Backend`、`Signal`、`BlockHandle`、`SubsystemHandle`、`VariableInfo`、`VariableView`、`ButcherTableau`、`SO3Integrator`、`SO3Representation`、`MathNamespace`、`ResourceNamespace` 和 `dump_system_to_file`。

相关页面：[系统搭建](/guide/system-building)、[编译器](/dev/core/compiler)、[建模约定](/guide/conventions)。
