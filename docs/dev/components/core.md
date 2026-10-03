# core 实现：分层、接口与扩展

`fly_ruler_core` 的实现跨 Python、Rust 与绑定层：Python 声明层把声明写进 Rust 构建器，Rust 负责模型、IR、编译与诊断，Python 的另一半实现各后端的 lowering 与代码生成。改一个功能之前先确认它属于哪一层，否则很容易只在一个后端上通过。这页给出全局概览与公开接口，逐层的细节见各章。

## 章节导览

| 章节 | 内容 |
| --- | --- |
| [架构与分层](core/01-architecture.md) | 三层职责、不变量、一次编译的六个阶段 |
| [声明与 IR](core/02-declaration-ir.md) | 声明函数、装饰器、FFI 句柄与 Rust 语义 IR |
| [编译与计划](core/03-compile-plan.md) | 静态检查、物化、布局、调度、雅可比与诊断 |
| [后端与代码生成](core/04-backends-codegen.md) | 后端协议、内置后端、目标与能力检查 |
| [运行时与产物](core/05-runtime-artifacts.md) | 变量视图、批量模型、内容寻址存储 |
| [扩展 core](core/06-extending.md) | 新增算子、后端与块的清单与门禁 |

## 架构原理

```mermaid
flowchart TB
  std["fly_ruler_std<br/>标准 Block、工程函数、仿真与记录"]
  dsl["fly_ruler_core 声明层<br/>block / system / dynamics / next_step"]
  ir["Rust：PyIrBuilder、模型与 IR"]
  compiler["Rust：编译、规划与诊断"]
  lowering["Python：按后端 lowering 与 codegen"]
  model["CompiledModel<br/>变量视图与可执行函数"]
  std --> dsl
  dsl --> ir
  ir --> compiler
  compiler --> lowering
  lowering --> model
```

Python 声明层只把声明写进 Rust 的 `PyIrBuilder`，不维护第二套建模图；Rust 侧持有模型、IR、编译与诊断；FFI 只暴露入口，不承载算法；Python 侧的后端 lowering 与代码生成把编译计划变成 NumPy、CasADi 或 JAX 上的函数。

### 一次编译经过的步骤

1. **声明期**：`@fr.block` 与 `@fr.system` 的函数体执行一次，把信号、端口、方程与连接写进 `PyIrBuilder`。这个阶段没有数值，符号表达式只有在声明期才有意义。
2. **模型与 IR**：Rust 侧把声明固定成系统结构（`PySystemIr`）、表达式节点（`PyExprNode`）与实例接口（`PyBlockInterface`），并把结构问题记成诊断（`PyDiagnostic`）。
3. **编译与规划**：`Compiler` 把系统 IR 编译成 `PyCompiledPlan`，其中包含变量空间、向量布局、切片计划、雅可比计划与派生量布局。默认开启的依赖裁切在这一步算出 `full`、`continuous`、`dynamics`、`transition`、`constraint`、`observation` 六个执行切片，记录每个执行入口依赖哪些表达式根。诊断在这个阶段汇总，一次性以 `ValueError` 抛出。
4. **lowering 与代码生成**：Python 侧根据 `Compiler.compile(..., target=...)` 指定的 target 和 `CompilerSpec` 数值设置生成源文件与可调用对象，打包成后端程序（连续函数、离散函数、约束函数、默认参数函数与各变量维度）。`prune_unused` 开启时只生成切片选中的活根与它们引用到的资源，关闭时按完整计划生成；`model.optimization` 的只读报告也从同一份切片数据算出。
5. **产物落盘**：内部 `_ArtifactStore` 把系统 IR、编译计划、后端源码与 native 产物写进 `artifact_dir`，维护 manifest、文件角色与校验和，并按内容键和 `cache_policy` 决定复用还是重建。这里有三层独立版本：外层 artifact manifest 为 schema 4；Python plan artifact 的 metadata 与 `plan_summary.json` 为 schema 6，其中摘要包含变量布局；压缩的 Rust `CompiledPlan` envelope 为 schema 8。后端程序布局另存为 `layout.json`，bundle 保存时也会携带布局。
6. **运行**：`CompiledModel` 把 `GeneratedModule`、`PyCompiledPlan` 与后端对象组合起来，对外暴露变量视图与执行函数。

### 语义边界

- **完整路径是公共定位方式**：`Root.plant::x` 是根系统下 `plant` 拥有的信号 `x`，`Root::position` 是根系统导出的输出。Python 侧不暴露 Rust 的数字 `PortId`，端口、信号与布局都通过变量视图访问，下标不会写进用户代码。
- **诊断只有一次机会**：结构错误在编译期汇总成一份清单，你按清单修正声明后重新编译，运行期不会再重复检查结构。
- **目标与 backend 分开**：`fr.targets.*` 选择内置编译目标，`fr.backends.*` 提供 backend 实现及运行时数组操作；自定义 backend 通过 `fr.targets.PythonTarget(backend)` 传给编译器。NumPy、CasADi 与 JAX 的 lowering 不同，语义必须一致。
- **进程级状态只有 JAX**：JAX 默认使用 float32，FlyRuler 不会自动启用 x64。平台、预分配与 64 位开关都是进程级设置；需要 float64 时，用 `fr.configure_jax_runtime` 在首次导入 JAX 前显式确定。`model.to_numpy` 即使将结果转成 NumPy float64，也不能恢复先前 float32 运算已经舍入的精度；NumPy 与 CasADi 没有这层状态。
- **资源载荷留在 Python 侧**：`fr.resource` 注册的表数据由 Python 侧的 lowering 处理，Rust 只接收编译元数据，FFI 不传输大数组。

## 公开接口

`fly_ruler_core` 的顶层导入名由 `python/fly_ruler_core/__init__.py` 的 `__all__` 决定，分为四组：

| 分组 | 代表名字 | 说明 |
| --- | --- | --- |
| 声明 DSL | `fr.block`、`fr.system`、`fr.state`、`fr.dynamics`、`fr.export`、`fr.connect` | 构建期写入模型的全部动作，定义在 `python/fly_ruler_core/api/` |
| 编译与运行 | `fr.Compiler`、`fr.CompilerSpec`、`fr.CompiledModel`、`fr.targets`、`fr.backends`、`fr.configure_jax_runtime` | 数值设置、目标选择、backend 实现与 JAX 进程级设置 |
| 变量与取值 | `fr.VariableView`、`fr.VariableInfo`、`fr.BuildValue`、`fr.RuntimeInput`、`fr.NumpyArray` 等 | 初值、参数覆盖与运行期输入的载体 |
| 绑定类型与命名空间 | `fr.Signal`、`fr.BlockHandle`、`fr.SubsystemHandle`、`fr.math`、`fr.resource` | Rust 扩展类型声明写在 `python/fly_ruler_core/_core.pyi`；`math` 与 `resource` 是 Python 门面 |

编译结果由三个对象组成，排障时按这个顺序看：

| 对象 | 关键成员 | 用途 |
| --- | --- | --- |
| `CompiledModel` | `x`、`xdot`、`xd`、`u`、`p`、`y`、`effects`、`continuous_fn`、`discrete_fn`、`constrain_fn`、`n_x` 等维度属性、`to_numpy`、`dump` | 执行与变量读写；`to_numpy()` 将后端数组显式转换为宿主 NumPy |
| `VariableView` | `build`、`default`、`read`、`keys`、`names`、`infos`、`layout_rows`、`info`、`resolve`、`slice_for` | `keys`、`names`、`infos` 是按计划顺序排列的只读属性；`build()` / `read()` 映射扁平向量 |
| `Artifact` | `kind`、`key`、`path`、`cache_hit`、`files`、`dependencies`、`metadata` | 编译产物的索引；文件角色由 `ArtifactFile` 枚举 |

逐模块的签名、参数语义与示例见[API 参考](../../api/core/index.md)。

## 扩展点

新增一个可声明的符号操作，按这个顺序做，避免只在一个后端上通过：

1. 明确参数、维度与 dtype、支持的 target/backend、数学依据和错误行为。
2. 同步 Rust 的 IR 与编译器：新节点要能进入模型、参与规划并产生诊断。
3. 同步每个后端的 lowering 与模板，NumPy、CasADi、JAX 的语义必须一致。
4. 用独立于实现的预期值验证，例如手推递推或解析解。
5. 跨越 FFI 边界时同步 `_core.pyi`、wrapper 与类型检查；涉及 codegen 时重新生成并运行生成物。

路径相对 `packages/fly_ruler/`：

| 改动目标与源码位置 | 首先验证 |
| --- | --- |
| **声明函数与符号操作**：`python/fly_ruler_core/api/` | `just test` |
| **Rust 模型、IR 与规划**：`rust/src/model/`、`rust/src/ir/`、`rust/src/compiler/` | `just test-rust` |
| **PyO3 公共入口与类型声明**：`rust/src/ffi/`、`python/fly_ruler_core/_core.pyi` | `just test-rust`、`just check` |
| **NumPy、JAX lowering 与模板**：`python/fly_ruler_core/codegen/python/` | `just test-python-one tests/core/codegen` |
| **CasADi、native 与 C++ codegen**：`python/fly_ruler_core/codegen/casadi/` | `just test-python-one tests/core/codegen` |
| **编译产物存储与变量视图**：`python/fly_ruler_core/artifacts/store.py`、`artifacts/io.py`、`payloads.py`、`runtime/` | `just test` |
| **后端选择与运行时 ABI**：`python/fly_ruler_core/backends.py`、`backend_spec.py` | `just test` |
| **JAX 进程级配置**：`python/fly_ruler_core/jax_runtime.py` | `just test` |

FFI 只暴露入口，不承载并行算法；Python 的 resource payload 留在 Python 侧，Rust 只接收编译元数据。PyO3 的改动必须同步 `_core.pyi`、wrapper 与回归测试。Rust 侧的公开条目用中文 `///` 注释，随 `cargo doc` 发布。

## 验证

在 `packages/fly_ruler/` 下：

| 命令 | 覆盖范围 |
| --- | --- |
| `just check` | core 的 ruff 与 mypy（配置在 `tests/core/mypy.toml`） |
| `just test` | core 的 Python 测试（`pytest tests/core`） |
| `just test-rust` | Rust 单元与集成测试 |
| `just test-python-one tests/core/codegen` | 生成代码的行为（`pytest tests/core/codegen`） |
| `cargo doc --manifest-path rust/Cargo.toml --document-private-items` | 生成 Rust 文档，含私有项 |
| `just pre-commit` | 交付前的完整门禁 |

只跑单个测试文件时直接用虚拟环境里的 pytest，例如 `.venv/bin/pytest tests/core/test_api_compliance.py`。

在 `docs/` 下，注释与 API 参考由门禁守住：

| 命令           | 覆盖范围                                              |
| -------------- | ----------------------------------------------------- |
| `just api`     | 重新生成 `docs/api/core` 与 `docs/api/std`            |
| `just _drift`  | 检查生成结果是否与源码注释一致                        |
| `just _report` | 列出缺少摘要或小节注释的公开对象与 docstring 风格问题 |
| `just test`    | 文档站全部门禁，含链接、正文、图示、示例与注释检查    |

`just _drift` 与 `just _report` 是私有 recipe，不在 `just --list` 里。

## 相关页面

- [std 实现](std.md)：构建在 core 之上的 Block、工程函数与运行设施
- [声明式建模](../../guide/concepts/modeling.md)：使用者视角的声明方式
- [API 参考](../../api/core/index.md)：`fly_ruler_core` 的完整签名
