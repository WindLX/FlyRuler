# 内核概览

`fly_ruler_core` 是 FlyRuler 的编译与执行内核。它对外提供 Python-first 的建模 API，内部由 Rust 负责拓扑验证、向量布局和执行计划生成，最终通过 Python CodeGen 生成可直接运行的 `continuous_fn` / `discrete_fn` / `constrain_fn`。

## 模块结构

```text
python/fly_ruler_core/
├── core/api/
│   ├── definitions.py      # @fr.block / @fr.system
│   ├── declarations.py     # fr.input / fr.state / fr.output / fr.dynamics ...
│   ├── math_namespace.py   # fr.math
│   └── resource_namespace.py # fr.resource
├── compiler.py             # Compiler / CompilerSpec
├── codegen/
│   ├── numpy_codegen.py    # NumPyCodeGen
│   ├── casadi_codegen.py   # CasADiCodeGen
│   ├── jax_codegen.py      # JAXCodeGen
│   ├── structural_codegen.py  # 模板方法基类
│   ├── model.py            # CompiledModel
│   ├── variable.py         # VariableView / VariableInfo
│   └── templates/          # Jinja2 模板（discrete_fn、so3_helpers 等）
├── integrator/
│   ├── tableau.py          # ButcherTableau / get_tableau
│   └── so3.py              # SO3 RKMK 辅助
└── _core                   # PyO3 FFI 扩展模块（内部使用）

packages/fly_ruler_core/src/
├── lib.rs                  # _core Python 模块入口
├── model/                  # System / Block / Port / Topology 数据结构
├── ir/                     # 中间表示（SystemIr / ExprNode / OpRegistry）
├── compiler/               # 7 步编译管线
│   ├── check.rs
│   ├── materialize.rs
│   ├── route.rs
│   ├── layout.rs
│   ├── schedule.rs
│   ├── plan.rs
│   └── artifact.rs
├── ffi/                    # PyO3 薄封装
│   ├── builder.rs          # PyIrBuilder
│   ├── compiled.rs         # PyCompiledPlan / PyBlockProgram
│   ├── runtime.rs          # PyRouting / PyVectorLayout / PyEffectLayout ...
│   ├── compiler.rs         # PyCompiler
│   └── errors.rs           # Python 异常映射
└── error.rs                # FlyRulerError
```

## Python 暴露

用户只应导入 `fly_ruler_core` 公开包，不直接依赖 `_core` FFI 模块：

```python
import fly_ruler_core as fr
```

主要公开符号：

- **装饰器与声明**：`@fr.block`、`@fr.system`、`fr.input`、`fr.state`、`fr.dstate`、 `fr.param`、`fr.output`、`fr.dynamics`、`fr.next_step`、`fr.constrain`、 `fr.effects`、`fr.export`、`fr.connect`（以及 `>>` 操作符）、`fr.outputs`（旧兼容写法）
- **命名空间**：`fr.math`、`fr.resource`
- **核心类型**：`Signal`、`BlockHandle`、`SubsystemHandle`、`BlockDefinition`、 `SystemDefinition`、`VariableView`
- **编译器**：`Compiler`、`CompilerSpec`、`CompiledModel`
- **积分器**：`ButcherTableau`、`get_tableau`
- **序列化**：`dump_system`、`dump_system_to_file`

编译器默认将大 resource 和大参数默认值外置为 payload，并可导出 layout markdown，便于用户只拿生成代码和资产文件时手动配置 `x/xd/u/p/y` 向量索引。

`_core` 中的 `PyIrBuilder`、`PyCompiler`、`PyCompiledPlan` 等类型仅作为内部 FFI 实现，文档见 [Python 绑定](/dev/core/ffi)。

## 与 std 的关系

- `fly_ruler_core` 负责：建模 DSL、拓扑分析、代码生成、编译产物（`CompiledModel`）、`MathBackend` 后端协议。
- `fly_ruler_std` 负责：标准 Block 实现、物理库、仿真 loop、Recorder/AsyncRecorder、Trim/Linearization 运行时工具。

`fly_ruler_std` 完全构建在 `fly_ruler_core` 之上；新增标准 Block 不涉及 core 变更。

## 开发命令

```bash
cd packages/fly_ruler_core

just setup       # uv sync，准备 Rust/Python 开发环境
just build-dev   # maturin develop，将 _core 安装到当前 venv
just test        # cargo test + pytest
just test-rust   # 仅 Rust 测试
just test-python # 仅 Python 测试
just check       # clippy + ruff + mypy
```

针对 CodeGen 后端的测试示例：

```bash
pytest python/tests/test_codegen_numpy.py
pytest python/tests/test_codegen_casadi.py
pytest python/tests/test_codegen_jax.py
```

## 相关页面

- [拓扑模型](/dev/core/model)
- [分析管线](/dev/core/analysis)
- [编译器](/dev/core/compiler)
- [Python 绑定](/dev/core/ffi)
