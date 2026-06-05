# FlyRuler Core

`fly_ruler_core` 是 FlyRuler 的 Signal-first 建模与编译内核。Python
侧负责把用户声明的组件函数追踪为 `SystemIR`；Rust 侧负责拓扑、路由、
调度和向量布局分析；运行时表达式最终 lower 到 NumPy/CasADi/JAX 等
`MathBackend`。

## 功能概览

- `@fr.block` / `@fr.system` 声明式建模
- `Signal` 运算符和 `fr.math` 表达式 IR
- 输入、输出、状态、离散状态、参数和 effects 的统一声明
- `SystemIR -> PyTopology -> Rust analysis -> IR evaluator -> CompiledModel`
- 参数默认值、变量空间、monitor/probe 布局
- 面向多后端仿真、优化和学习控制的编译入口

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
    gain = Gain(key="gain")
    plant = StateSpace(key="plant")
    cmd >> gain.u
    gain.y >> plant.u
    return fr.outputs(y=plant.y + gain.y)


system_ir = Demo(name="demo")
model = fr.Compiler(fr.CompilerSpec(integrator_cls=SomeIntegrator, dt=0.01)).compile(
    system_ir
)
p = model.p.build({})  # 缺失参数使用 fr.param(default=...)，否则补 0
```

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
just develop
just test
just check
```

直接使用 `uv`：

```bash
uv run pytest -q
uv run ruff check python/fly_ruler_core python/tests
```

## 包结构

| 路径 | 职责 |
| --- | --- |
| `python/fly_ruler_core/core/api/` | `@fr.block`、`@fr.system`、声明函数、`fr.math`、`fr.resource` |
| `python/fly_ruler_core/core/runtime/` | 编译产物运行时、表达式求值、变量空间 |
| `python/fly_ruler_core/compiler.py` | `Compiler.compile(PyIrBuilder)` |
| `src/ir/` | Rust SystemIR、ExprNode、op registry、接口定义 |
| `src/compiler/` | validate → materialize → route → layout → schedule → plan → artifact |
| `src/ffi/` | PyO3 authoring/builder/compiled/runtime 薄封装 |

## 设计边界

FlyRuler Core 是领域建模编译器，不是 JAX/CasADi 的替代品。它编译控制与
飞行动力学系统的组件语义、拓扑、布局和仿真契约；数值表达式、自动微分、
JIT 和优化继续由后端生态承担。


## TODO

- [x] ~~fr.output 连接/恒等行为~~ — `fr.output` 不再通过 `identity` 表达式包装，
  改在 Rust 侧 `override_expr_meta()` 直接覆盖 shape/dtype，消除冗余 wrapper。
- [x] ~~fr.system 作用域内 expr 隐式创建 block~~ — `auto_expr_block()` 已在 Rust 侧
  实现，由 `fr.connect` 和 `>>` 操作符自动触发。
- [x] ~~fr.output dim 必填~~ — `fr.output(name, value)` 已可从 Signal/常量/常见表达式推断 `dim`/`dtype`，显式参数仍可覆盖。
- [x] ~~fr.param dim 必填~~ — `fr.param(name, default=...)` 已可从 default 推断 `dim`，旧式 `fr.param(name, dim, ...)` 保留。