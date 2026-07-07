# 编译器

`Compiler` 只接受 `PyIrBuilder`（由 `@fr.system` 返回）。它不是 JAX/CasADi 的
替代品，而是 FlyRuler 的领域编译器：负责组件语义、拓扑、执行顺序、向量布局、
effects 和仿真步进契约；数值表达式最终委托 `MathBackend`。

## CompilerSpec

```python
spec = fr.CompilerSpec(
    integrator="rk4",
    dt=0.01,
    backend="numpy",
)
model = fr.Compiler(spec).compile(builder, NumpyBackend)
```

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `integrator` | `str \| None` | 积分器名称，如 `"euler"`、`"rk4"`、`"midpoint"`、`"dop853"`；`None` 时不做积分 |
| `dt` | `float` | 仿真步长 |
| `backend` | `str` | 代码生成后端：`"numpy"`、`"casadi"`、`"jax"` |
| `output_dir` | `str \| None` | 可选，将生成的 Python 源码写入磁盘 |

`compile(builder, backend)` 的第二个参数 `backend` 是运行时后端类（如 `NumpyBackend`），
负责 flat vector 的 pack/unpack 和类型适配。该参数可选：未提供时自动从 `CompilerSpec.backend` 解析。

## 编译流程

```text
@fr.system body
  -> PyIrBuilder (Rust TLS-backed)
  -> PyCompiler.compile_from_builder(builder)
  -> Rust 7-step pipeline (validate / materialize / route / layout / schedule / plan / artifact)
  -> PyCompiledPlan
  -> CodeGen backend (NumPyCodeGen / CasADiCodeGen / JAXCodeGen)
  -> Jinja2 templates
  -> generated Python source
  -> exec() -> CompiledModule
  -> CompiledModel
```

Rust 只处理元数据（路径、维度、类型、连接关系）；真正的 block 表达式求值代码和系统编排代码由 Python CodeGen 生成。Resource 数据也完全留在 Python 侧，Rust IR 只保存资源元数据。

大数组 payload（默认超过 1024 个元素）会从系统 JSON 和生成源码中剥离。落盘 codegen 时，编译器在源码旁生成 `<model>_<backend>_assets.npz` 和 `<model>_<backend>_layout.md`；内存编译时，payload 直接注入执行命名空间。

## CodeGen 后端

### `NumPyCodeGen`

生成调用 `np.*` 的纯 Python 函数，可直接在 NumPy 上运行。支持 batch 维度。

### `CasADiCodeGen`

生成 `ca.SX` / `ca.DM` / `ca.mtimes` / `ca.vertcat` 代码，兼容 CasADi 符号求值和自动微分。

### `JAXCodeGen`

生成 `jnp.*` 代码；`discrete_fn` 使用 `单步 JAX 函数` 实现单步积分积分，天然兼容 `vmap` / `jit`。

### 共享结构

三种后端都继承 `StructuralCodeGen`（模板方法基类），复用模块结构：

- unpack/pack helper（扁平向量 ↔ 符号变量）
- block functions（每个 Block 的 `compute`、`dynamics`、`next_step`、`constrain`、`effects`）
- system functions（`continuous_fn`、`discrete_fn`、`constrain_fn`）
- SO3 RKMK helper（`so3_helpers.jinja2`）

Jinja2 模板位于 `codegen/templates/`，包括：

- `block_functions.jinja2`
- `system_functions.jinja2`
- `discrete_fn.jinja2`
- `discrete_fn_scan.jinja2`（JAX 专用）
- `so3_helpers.jinja2`
- `unpack_pack.jinja2`
- `resource_init.jinja2`

## 生成函数的语义

`continuous_fn(t, x, xd, u, p, **kw)`：

```text
返回 (xdot, xd_next, y, effects)
```

- `xdot`：连续状态的切空间速度（已考虑 SO3 切空间）
- `xd_next`：离散状态更新值
- `y`：系统输出
- `effects`：flat effect 向量

`discrete_fn(t, x, xd, u, p, **kw)`：

```text
返回 (x_next, xd_next, y, effects)
```

- 在内部使用 `ButcherTableau` 内联积分多步
- 支持 SO3 RKMK：四元数状态按 $q_{next} = q * Exp(\phi)$ 推进
- 返回整条轨迹，而不是单步结果

`constrain_fn(t, x, xd, u, p, **kw)`：

```text
返回 x_constrained
```

- 在 `discrete_fn` 积分后调用
- 用于 `fr.constrain({state: expr})` 声明的状态约束，例如四元数归一化

## CompiledModel

| 属性 / 方法 | 说明 |
| --- | --- |
| `resource_data` | 编译时收集的资源数据 dict，通过 `functools.partial` 自动注入到 `continuous_fn` / `discrete_fn` / `constrain_fn` 调用中 |
| `dump()` | 返回包含 `backend`、`dt`、`source_code_snippet`、维度、执行顺序等元数据的字典 |
| `plan` | `PyCompiledPlan`，包含 routing / layout / schedule / contexts 等元数据 |
| `dt` | 仿真步长 |
| `backend` | 生成该模型时使用的 Python backend 类 |
| `x`, `xdot`, `xd`, `u`, `p`, `y`, `effects` | `VariableView`，用于 pack/unpack 扁平向量 |
| `continuous_fn` | `(t, x, xd, u, p, **kw) -> (xdot, xd_next, y, effects)` |
| `discrete_fn` | `(t, x, xd, u, p, **kw) -> (x_next, xd_next, y, effects)` |
| `constrain_fn` | `(t, x, xd, u, p, **kw) -> x_constrained` |
| `model.<space>.build(...)` | 从路径/变量名字典构建扁平向量 |
| `model.<space>.read(..., by="path" \| "name")` | 从扁平向量读取字典 |
| `get_effects(flat)` | 读取 effects（替代旧版的 `get_monitor`） |
| `param_defaults` | 路径到默认值的 dict，来自 `fr.param(default=...)` |
| `export_layout_markdown(path=None, *, include_defaults=False)` | 导出 `x/xdot/xd/u/p/y` 向量布局说明 |

## 参数默认值

`fr.param(default=...)` 的默认值保存在 `CompiledModel.param_defaults` 中。
`model.p.build({})` 会自动使用默认值；没有默认值的参数补零。默认值不改变
Rust layout，只影响参数向量构建和 effect tracing。

较大的参数默认值会进入 payload registry；Graph 和轻量 JSON 只显示形状、dtype、大小和 checksum 摘要，`model.p.build()` 对外行为不变。

## 设计边界

FlyRuler compiler 不实现 AD、JIT、通用 array frontend 或优化器。它只编译
系统建模 IR；数值能力由 NumPy/CasADi/JAX 后端提供。
