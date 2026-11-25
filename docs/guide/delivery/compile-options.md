# 设置编译选项

`compiler.prepare` 与 `compiler.compile` 之间有一套细粒度的选项与自省机制，用于控制 **CasADi Block 符号表示**、**缓存复用与编译报告**、**产物保存与恢复**，以及**未使用表达式的依赖裁切**。

对应示例：`packages/fly_ruler/examples/core/compile.py`、`packages/fly_ruler/examples/core/casadi_blocks.py`。基础的三大后端选择与缓存策略见[选择数值后端](/guide/concepts/compilation)。

## 准备、编译与恢复示例

<<< @/../packages/fly_ruler/examples/core/compile.py#03-compile-1

<<< @/../packages/fly_ruler/examples/core/compile.py#03-compile-2

- `ModelProgram`（由 `compiler.prepare` 返回）已固定数值设置 `ModelSettings` 与准备好的资源（例如三次样条系数），保存后可在其他进程中通过 `artifacts.read_program(path)` 恢复并直接编译到新目标。
- 自定义后端可通过 `targets.PythonTarget(backend)` 传入 `compiler.compile`。

## CasADi 的 Block 表示 {#casadi-的-block-表示}

默认情况下，`CasadiOptions(block_mode="auto")` 会为每个 Block 自动选择合适的 CasADi 符号表示：大型矩阵乘法、插值表、稀疏乘积与嵌套导数使用 **MX**，标量运算量不超过预算（1024）的小型块使用 **SX**。

需要针对特定块显式指定时，可通过 `overrides` 传入完整、大小写敏感的 **Block 实例路径**（`"mx"` 或 `"sx"`）：

<<< @/../packages/fly_ruler/examples/core/casadi_blocks.py#block-policy

::: tip 内部表示与外部符号视图相互独立

`CasadiOptions` 仅控制生成的 CasADi 计算图内部各块的表示，调用方仍可自由使用 `model.sx` 与 `model.mx` 视图，变量视图的 `build`/`read`/`default` 用法保持不变。可通过 `model.target_program.description.block_decisions` 查看每个块的实际决策与开销估计。

:::

## 编译报告与产物恢复

每次调用 `compiler.compile(...)` 都会在 `model.compilation_report` 中记录分阶段事件（`events`）与总耗时（`total_seconds`），其中命中缓存的阶段状态为 `cache_hit`：

<<< @/../packages/fly_ruler/examples/core/compile.py#03-compile-3

将模型程序或目标产物保存到磁盘，以便后续进程直接加载或部署：

<<< @/../packages/fly_ruler/examples/core/compile.py#03-compile-4

- **只读查看元数据**：`info = artifacts.open(path).describe()` 可直接读取 `info.settings.dt`、`info.initial_values["x"]` 及各变量路径与单位，无需绑定运行环境。
- **直接绑定运行**：`runtime.bind(path)` 按产物内记录的目标直接绑定执行（从路径绑定时 `compilation_report` 为 `None`）。
- **检查目标入口**：`target = artifacts.read_target(path)` 可在执行前查看 `target.description.entries["discrete"]` 与 `operator_requirements`。

::: details 进阶：CasADi 与 Python 目标的恢复前提

CasADi 与完全降层的 native 目标保存共享计算图或二进制，恢复时无需重新注册历史算子提供者；NumPy 与 JAX 目标恢复生成模块时，需先按 `requirements.runtime.operators` 注册对应的运行期算子提供者。若从已保存的 CasADi 目标继续导出 C++/PX4，详见[保存与导出产物](/guide/delivery/artifacts#从保存的-casadi-目标继续导出)。

:::

## 部署时选择保留哪些诊断 {#关闭诊断出口}

调试时可以用 `fr.effect` 记录中间值。部署时如果只需要正式输出和状态更新，在构建同一个顶层系统时关闭诊断即可，不用给每个块加条件分支：

```python
import fly_ruler_core as fr

with fr.build_options(fr.BuildOptions(include_effects=False)):
    declaration = Aircraft.build("Root")

program = fr.compiler.prepare(declaration, settings=fr.ModelSettings(dt=0.01))
```

默认的 `include_effects=True` 保留所有诊断。设为 `False` 对整棵模型树生效；`continuous_fn`、`discrete_fn` 仍返回相同结构，但 effects 向量长度为零。

如果只需要部分诊断，在 `fr.effect(..., group="control")` 上声明组，再用 `BuildOptions(include_effects=frozenset({"control"}))` 构建。组名区分大小写，按整树精确匹配；用 ASCII 字母开头，后接字母、数字、下划线或连字符，可以用点连接多段（点不表示层级）。未写 `group` 的诊断属于 `"default"`，按组构建时要显式选中该组才会保留。未知组会在构建结束时报错，空集合不保留任何诊断。

`program.effect_catalog` 列出本次模型配置声明的所有完整诊断路径及其组，`program.effect_groups` 返回排序后的组名。目录也包含被裁掉的条目，并随产物保存；实际能读哪些诊断、如何切 effects 向量，以 `program.layout.spaces["effects"]` 为准。旧产物没有目录时，这两个目录查询返回 `None`，既有布局仍可用。要启用被裁掉的组，须用原声明重新构建；同一路径在不同构建版本的向量偏移可能不同。

例如，控制器返回有界命令 `u`，另外用一次无约束线性求解和一次分配误差计算生成两项诊断。关闭诊断后，不会为了这两个结果在每拍求解或计算误差；有界命令本身需要的增益矩阵和输入残差仍会计算。Python 在声明时仍会执行构造表达式的代码。保持默认的 `prune_unused=True`，还能裁掉失去最后一个消费者的上游块输出；公开输出、状态更新和约束仍是保留计算的依据。

## 依赖裁切与优化报告 {#依赖裁切与优化报告}

`CompileOptions.prune_unused`（默认 `True`）会在代码生成前按 `continuous`、`dynamics`、`transition`、`constraint` 与 `observation` 等执行入口的可达闭包，移除未参与任何输出、状态更新或约束的死分支表达式根。

依赖裁切保持所有状态、端口路径、向量槽位与数值结果完全一致，只减少生成代码中的冗余计算。关闭或开启裁切后的差异可通过 `model.optimization` 对比：

<<< @/../packages/fly_ruler/examples/core/compile.py#03-compile-5

::: details `OptimizationReport` 的阅读要点

- `entries` 按执行入口列出 `strategy`、`total`、`retained` 与 `roots`；`removed_roots` 列出全局被裁掉的表达式根。
- 计数单位为**表达式根**（而非后端指令数）。启用裁切且移除了死分支时，新编译会发出一条 `RuntimeWarning`；缓存命中时不重复提示。
- 被裁掉的死分支即使包含当前后端不支持的算子也不会报错，只有存活分支才会触发 `BackendCapabilityError`。

:::

## 常见报错排查

| 现象 | 排查方向 |
| --- | --- |
| `cache="readonly"` 下报错缺失 | 该策略仅允许命中现有缓存；首次编译或修改后请改用 `"reuse"` 或 `"refresh"` |
| 修改声明后编译结果未更新 | 默认 `"reuse"` 按声明 IR 与选项内容作缓存键，确认改动已进入 `System.build()`，或临时使用 `"refresh"` |
| 收到 `FlyRuler pruned ...` 警告 | 模型中存在未连接到输出或状态的表达式根，可查看 `model.optimization` 核对具体被裁切的路径 |
| `compilation_report` 为 `None` | 从已保存路径 `runtime.bind(path)` 恢复时无编译过程；块级表示决策可从 `target_program.description.block_decisions` 读取 |
| 产物目录体积持续增长 | 开发期可传 `OperationContext(store=None)` 使用临时工作区，或定期清理 `store` 目录 |

## 下一步

- [选择数值后端](/guide/concepts/compilation)：回顾三大后端、JAX `x64` 配置与缓存基础
- [保存与导出产物](/guide/delivery/artifacts)：native 扩展、固定批量模型与 C++/PX4 工程导出
- [编译器 API](/api/core/compiler/) 与 [产物 API](/api/core/artifacts/)
