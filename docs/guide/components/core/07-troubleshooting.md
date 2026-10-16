# 排障

core 的错误可以分成三个阶段：声明期（`fr.block` / `fr.system` 跑完之前）、编译期（`fr.Compiler` 工作期间）、运行期（调用 `discrete_fn` 等函数之后）。先确定手上的报错属于哪一段，再按这一段的线索查，比从日志末尾往回猜要快。

## 先做这三件事

1. **读报错里的路径与操作名**。core 的错误通常带着 `path`（如 `Root.plant::state`）与 `operation`，它们直接指向出问题的信号或算子。
2. **打开模型自省**。`model.provenance` 说明这份模型是哪个后端、哪份产物键产出的；`model.inspect` 给出 sources、system_ir、raw_plan、runtime_files；`model.compilation_report.events` 记录编译各阶段与 `cache_hit`；`model.dump()` 打一份完整快照。把这几样贴出来，绝大多数问题一眼可见。
3. **缩到最小**。`packages/fly_ruler/examples/core/` 下的示例都能独立运行，把出错模型按示例的结构删到只剩一个块、一个输入、一个状态，问题通常自己现形。

## 声明期

| 报错或现象 | 原因 | 处理 |
| --- | --- | --- |
| `n_out=… does not match values output size …` | `fr.resource.interpolator(...)` 的 `n_out` 与 `values` 尾部维度不符 | 去掉 `n_out` 让它自动推断，或按 `values` 形状改 |
| `Interpolator values leading dimensions must match grid lengths` | `values` 的前导维度与 `grid_points` 各轴长度不一致 | 网格几维、`values` 前面就写几维 |
| `Each interpolator grid must be a 1-D array with at least two points` | 网格点写成了标量、空数组或长度 1 | 每个轴的网格点用长度 ≥2 的一维数组 |
| `Unsupported interpolator method: …` | 选了不支持的插值方式（多维只支持 `"linear"`） | 改成 `"linear"`，或把多维插值拆成多个一维 |
| `BackendCapabilityError` | 目标后端不支持模型中的内建操作 | 按 `reason` 与 `path` 改写表达式或选择支持的后端 |
| `OperatorError` | 用户算子缺定义、版本、后端能力或实现修订不匹配 | 新进程显式注册相同提供者；修订变化后重新编译 |
| 声明时形状对不上 | 标量、`(1,)`、`(2,)` 混用；向量的维度必须显式 | 统一写元组；一维量可用整数简写 |
| 端口没接上 | 输入端口未连接，或连接的两端形状不一致 | 用 `>>` 明确连接；对照 `model.x.keys` / `model.u.keys` 检查路径 |

## 编译期

| 报错或现象 | 原因 | 处理 |
| --- | --- | --- |
| 找不到后端 / 导入失败 | 该后端没装：JAX 需要 `uv add "fly-ruler[jax]"` | 装好 extras 再编；CasADi 随发行包一起装 |
| `cache_policy="readonly"` 下报产物缺失 | 这就是该策略的语义：只复用、不重编 | 换 `"reuse"` 或 `"rebuild"` |
| 改了声明结果没变 | 默认 `"reuse"` 命中旧产物 | 确认改动进了 `System.build()`；必要时改用 `"rebuild"` 或换 `artifact_dir` |
| JAX 策略没生效 | `fr.configure_jax_runtime(...)` 是进程级设置 | 在编译之前调用 |
| 想知道这次编了什么 | —— | 读 `model.compilation_report`，看事件状态里的 `cache_hit` 与各阶段耗时；把 `verbosity` 调高 |
| 收到 `FlyRuler pruned ...` 警告 | 当前新编译至少有一个执行入口裁掉了表达式根 | 查看 `model.optimization.entries` 的 `total` / `retained` 和 `removed_branches`；全局分支数可为零，入口根数按入口累加 |
| native / C++ 产物构建失败 | 本机缺 C++ 工具链（示例用 `--native`、`--build-cpp` 才触发） | 装好编译器与 CMake，或只在需要时导出 |

## 运行期

| 报错或现象 | 原因 | 处理 |
| --- | --- | --- |
| 结果全零 | `build({...})` 里没给的项用默认值或零填充；路径拼错也会静默填零 | 用 `model.x.keys`、`model.u.keys` 打印真实路径 |
| `expected N values for shape S, got M` | 传给后端打包操作的数组元素个数与声明形状不符 | 检查 `build` 的入参形状，标量写成 `[x]` 而不是 `x` |
| 参数没生效 | 参数向量没用 `model.p.build({...})` 覆盖 | 从 `model.p.default()` 出发改需要动的项 |
| 按名字取值取错 | `read(x)` 不带 `by="path"` 时按变量名索引 | 只用一种索引方式；跨块取值一律用完整路径 |
| 类型不是宿主 NumPy | 各后端返回自己的数组类型 | 先 `model.to_numpy(...)` 再断言、打印或画图 |
| `load` 回来的模型行为不同 | 恢复时用了不同后端，或产物键已过期 | 用保存时一致的后端；对照 `model.provenance.key` 与 artifact 路径 |
| 约束看起来没生效 | `fr.constrain` 是每步推进后投影一次，不是把不等式交给积分器 | 确认投影表达式写对；越界幅度与步长、积分方法有关，必要时调小 `dt` |
| JAX 与高精度参考有差异 | JAX 默认使用 float32，FlyRuler 不会自动开启 x64；转成 NumPy float64 也不会恢复已舍入的精度 | 按参考结果的精度要求，在首次导入 JAX 前显式设置 `enable_x64=True` |
| 长时间衰减后 native 步进变慢 | 状态进入 subnormal，CPU 算术开销可能上升 | 用 [subnormal 探针](05-codegen.md#subnormal-浮点执行策略)复现；评估数值影响后再显式选择 `flush_to_zero` |
| `denormal_mode` 不匹配，无法加载归档 | 加载 target 与保存时的执行策略不同 | 使用保存时相同的模式；省略字段只适用于 inherit 归档 |
| 不同后端的极小值一个为零、一个非零 | CPU/设备的 subnormal 执行规则可能不同，即使均为 float64 | 用同一探针检查实际环境；inherit 保留环境，不强制所有后端使用相同浮点模式 |
| SO(3) 状态漂移 | 积分方式与表示不匹配 | 检查 `fr.SO3Representation` 与 `fr.SO3Integrator`（`"rkmk"` / `"projected"`） |

## 需要更多帮助时

把这段信息一起给出，定位会快很多：

- 最小复现脚本（只用 `fly_ruler_core` 与 NumPy），以及 `just test-examples` 是否通过
- 报错全文（含 `path`、`operation`、`reason` 字段）与 `model.dump()` 或 `model.inspect` 的输出
- `fly_ruler_core` 版本，以及用的哪个后端（`model.backend.name`）与 `CompilerSpec` 设置

## 相关页面

- [声明模型](/guide/components/core/01-declare)：端口、状态、约束与 effects 的语义
- [运行与变量视图](/guide/components/core/04-run)：路径规则、变量视图与结果读取
- [编译与后端](/guide/components/core/03-compile)：缓存策略与编译报告
- [代码生成与产物](/guide/components/core/05-codegen)：native、C++ 与 PX4 导出的前置条件
- [核心概念：编译与后端](/guide/concepts/compilation)
