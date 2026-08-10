# FlyRuler Core

`fly_ruler_core` 是 FlyRuler 的 Signal-first 建模与编译内核。Python
侧负责把用户声明的组件函数追踪为 `SystemIR`；Rust 侧负责拓扑、路由、
调度和向量布局分析；CodeGen 后端生成纯 Python 源码（NumPy/CasADi/JAX）。

## 功能概览

- `@fr.block` / `@fr.system` 声明式建模
- `Signal` 运算符和 `fr.math` 表达式 IR
- 输入、输出、状态、离散状态、参数和 effects 的统一声明
- `SystemIR -> Rust analysis -> CodeGen -> CompiledModel`
- 参数默认值、变量空间、effect/probe 布局
- System 级 `fr.jacobian()`，自动处理 Quaternion/RotationMatrix 的 3 维右平凡化 SO3 切空间
- 三个 CodeGen 后端：NumPy, CasADi, JAX

Rust FFI 内部仍使用 topology block/system/port 术语；这些是执行图实体，
不是用户继承的 Python `Block` / `System` 类。

## 最小示例

```python
import fly_ruler_core as fr


@fr.block
def Gain():
    u = fr.input("u", (1,))
    k = fr.param("gain", (1,), default=[2.0])
    fr.output("y", k * u, dim=(1,))


@fr.block
def StateSpace():
    x = fr.state("x", (1,))
    u = fr.input("u", (1,))
    A = fr.param("A", (1, 1), default=[[0.0]])
    B = fr.param("B", (1, 1), default=[[1.0]])
    y = x
    dx = A @ x + B @ u
    fr.output("y", y, dim=(1,))
    fr.dynamics({x: dx})


@fr.system
def Demo():
    cmd = fr.input("cmd", (1,))
    gain = Gain(name="gain")
    plant = StateSpace(name="plant")
    cmd >> gain.u
    gain.y >> plant.u
    return fr.export(y=plant.y + gain.y)


model = fr.Compiler(
    fr.CompilerSpec(dt=0.01, verbosity="summary")
).compile(Demo(name="demo"))
x0 = model.x.build({"Root.plant::x": [0.0]})
xd0 = model.xd.build()
u0 = model.u.build({"Root::cmd": [1.0]})
p0 = model.p.default()

# 单步积分（使用内联 Butcher tableau 积分器，默认 Euler）
x_next, xd_next, y, effects = model.discrete_fn(0.0, x0, xd0, u0, p0)
```

编译模型通过 `n_x/n_xdot/n_xd/n_u/n_p/n_y/n_e` 暴露完整 flat-vector ABI；`n_e` 等于 `model.effects.total_size`。backend artifact 的 layout Markdown 同时描述 effects 路径和 slice，生成 Python 源码导出 `_N_E`，native/C++/PX4 wrapper 导出 `N_E`。

默认编译产物写入项目的 `build/flyruler`，其中包含轻量 IR、压缩 Rust plan、backend 源码、外置 assets 和向量布局。`CompilerSpec.cache_policy` 支持 `reuse`、`rebuild`、`readonly` 和 `off`；`Compiler.load_artifact(model.artifact.path)` 可在新进程中精确恢复。

`CompilerSpec.verbosity` 支持 `quiet`、`summary`、`detailed` 和 `debug`。默认 `quiet` 保持库调用静默；其它级别逐步显示 cache、Rust plan、backend lowering、CasADi Function、artifact 和总耗时。`color=True` 默认使用 Rich 彩色渲染并根据输出流是否为终端决定是否写 ANSI；传 `color=False` 可强制使用纯文本。结构化结果始终保存在 `model.compilation_report`，即使没有启用终端输出也可用于测试或性能记录。

安装 `fly-ruler-core[casadi]` 后，`fly_ruler_core.codegen` 还提供 pybind11 native module、通用 C++ project 和 PX4 external module 生成，不需要单独的 native extra。

## Python / Rust 边界

Python 侧负责：

- 用户 DSL 与 tracing
- `SystemIR` / `BlockIR` / `Signal` / `Expr`
- 表达式到 `MathBackend` 的运行时求值
- `CompiledModel` 变量空间和参数默认值

Rust 侧负责：

- `PyTopology` 实体管理
- 连接合法性检查
- routing、schedule、layout、execution plan
- 稳定的 `BlockId` / `PortId` / `SystemId` FFI

`TopologyMaterializer` 是 Python 侧唯一直接调用 `PyTopology.add_block`、
`add_input`、`add_output` 等 FFI 方法的模块。

## 开发命令

```bash
just setup
just build-dev
just test
just check
```

直接使用 `uv`：

```bash
uv run pytest -q
uv run ruff check python/fly_ruler_core python/tests
```

## Backend parity tests

FlyRuler 的表达式语义以 NumPy/JAX 的 row-major 数组行为为准。CasADi 的
`reshape()` / `vec()` 原生采用 column-major 语义，因此 CasADi CodeGen 必须在
lowering 时显式转换，保证下面这些操作在所有后端一致：

- `fr.math.reshape(x, shape)`：按 row-major 读取和填充。
- `fr.math.flatten(x)`：按 row-major 展平。
- 由 Signal 组成的 `fr.math.matrix([[...], [...]])`：列表中的每一行保持为矩阵行，
  不能被 CasADi 的列主序拼接隐式转置。

这类 bug 很容易在简单标量系统里漏掉，但会直接破坏 DCM、坐标变换和飞行动力学
模型。相关回归测试在 `python/tests/test_codegen_backends.py`：

```bash
uv run pytest python/tests/test_codegen_backends.py -q \
  -k 'casadi_vs_numpy_row_major_reshape or casadi_vs_numpy_signal_matrix_rows'
```

这些测试会同时生成 NumPy 和 CasADi 代码并做数值比较，不只是检查源码字符串。
如果将来改动 CasADi lowering、shape op、matrix/vector/flatten op，至少应先跑
上述定点测试，再跑完整 backend 测试。

## 包结构

| 路径 | 职责 |
| --- | --- |
| `python/fly_ruler_core/api/` | `@fr.block`、`@fr.system`、声明函数、`fr.math`、`fr.resource` |
| `python/fly_ruler_core/codegen/` | NumPy/CasADi/JAX backend、native、C++ 与 PX4 codegen |
| `python/fly_ruler_core/runtime/` | 编译产物运行时、变量空间 |
| `python/fly_ruler_core/compiler.py` | `Compiler.compile(PyIrBuilder)` → CodeGen → CompiledModel |
| `src/ir/` | Rust SystemIR、ExprNode、op registry、接口定义 |
| `src/compiler/` | validate → materialize → route → layout → schedule → plan → artifact |
| `src/ffi/` | PyO3 authoring/builder/compiled/runtime 薄封装 |

## 设计边界

FlyRuler Core 是领域建模编译器，不是 JAX/CasADi 的替代品。它编译控制与
飞行动力学系统的组件语义、拓扑、布局和仿真契约；数值表达式、自动微分、
JIT 和优化继续由 CodeGen 后端生态承担。

积分器通过 Butcher tableau 在 codegen 时内联展开（Jinja2 模板），不再有
独立的运行时积分器类。discrete_fn 返回单步积分 `(x_next, xd_next, y, effects)`。

SO3 连续状态默认使用 RKMK 流形积分（`CompilerSpec(so3_integrator="rkmk")`）。`fr.state(..., (4,), manifold="SO3")` 使用 scalar-first quaternion 存储，`fr.state(..., (3, 3), manifold="SO3")` 使用 row-major rotation matrix 存储；两者的动力学均输出 3 维 body-frame 切空间导数。显式使用 `CompilerSpec(so3_integrator="projected")` 时，quaternion 采用欧氏更新后归一化，rotation matrix 采用欧氏更新后 modified Gram–Schmidt 投影。投影模式更简单快速，但在大步长或高角速度下几何精度弱于 RKMK。


## TODO

- [x] ~~fr.output 身份包装~~ — `fr.output` 不再通过 `identity` 表达式包装，
  改在 Rust 侧 `override_expr_meta()` 直接覆盖 shape/dtype。
- [x] ~~fr.system 作用域内 expr 隐式创建 block~~ — `auto_expr_block()` 已在 Rust 侧
  实现，由 `fr.connect` 和 `>>` 操作符自动触发。
- [x] ~~fr.output dim 必填~~ — `fr.output(name, value)` 已可从 Signal/常量/常见表达式推断 `dim`/`dtype`。
- [x] ~~fr.param dim 必填~~ — `fr.param(name, default=...)` 已可从 default 推断 `dim`。
- [x] ~~eval 模式~~ — 已移除 AST 解释执行，统一为 CodeGen（NumPy/CasADi/JAX）。
- [x] ~~simulate_fn~~ — 已合并到 discrete_fn，discrete_fn 返回单步积分 `(x_next, xd_next, y, effects)`。
- [x] ~~运行时 Integrator~~ — 已移除 8 个旧积分器文件（844 行），改为 codegen 内联 Butcher tableau。
- [x] ~~Jinja2 模板化~~ — discrete_fn 和 so3_helpers 已迁移到 Jinja2 模板（`codegen/templates/`），通过 backend hook 属性解决 CasADi/NumPy/JAX API 差异。
