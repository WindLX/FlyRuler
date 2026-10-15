# 后端与代码生成

后端是「把计划变成可调用对象」的实现。core 内置 NumPy、CasADi、JAX 三条路径，另外提供 native（C++ 编译成扩展）、C++ 工程与 PX4 模块导出；它们都通过同一组公开协议接入。

## 协议：三步接入

`python/fly_ruler_core/backend_spec.py` 定义了全部协议：

| 协议 | 方法 | 职责 |
| --- | --- | --- |
| `BackendGenerator` | `compile(...)`、`restore(...)` | 把计划生成为可执行模块（源码 + 运行时函数）；`restore` 从已保存的源码恢复 |
| `RuntimeOps` | `array`、`zeros`、`flatten`、`reshape`、`slice`、`size`、`concatenate`、`to_numpy` | 扁平向量的打包与解包原语，供 `VariableView` 使用 |
| `Backend` | `runtime`、`create_codegen()`，以及转发上表全部方法的便捷成员 | 后端描述：名称、代码生成工厂、运行时工厂 |

`Backend` 是 `frozen` dataclass：名字进产物键，所以**改后端名字会换缓存目录**，这是有意的（改了实现就该重建）。自定义后端只要构造一个 `Backend` 实例，再用 `fr.targets.PythonTarget(backend)` 传给编译器即可；`examples/core/extensions.py` 是一份完整实现。

## 内置后端与目标

`backends.py` 把内置后端注册成模块级对象（`fr.backends.numpy`、`fr.backends.jax`、`fr.backends.casadi`、`fr.backends.torch`），各自的代码生成与运行时工厂是私有函数。Torch 后端默认 CPU、float32；`_configured_torch(device, dtype)` 为 `TorchTarget` 生成绑定具体设备与精度的 `Backend`，设备与精度写进 `Backend.options` 并进入 program 内容键。

`targets.py` 定义编译目标，与后端分开：

| 目标 | 含义 |
| --- | --- |
| `PythonTarget(backend)` | 用 `BackendGenerator` 生成 Python 模块（NumPy/JAX/CasADi 与自定义后端都走这里） |
| `TorchTarget(device, dtype)` | 生成 eager PyTorch 模块；设备与精度只作用于该模型，`fr.targets.torch` 是 CPU/float32 简写 |
| `NativeTarget(build_type=...)` | 生成本机 C++ 扩展并编译成可导入模块 |
| `NativeBatchTarget(batch_size, num_threads, build_type)` | 生成本机批量扩展，一次推进固定批大小的多份样本 |
| `CppTarget(project_name, ...)` | 导出可独立编译的 C++ 工程（CMake） |
| `Px4Target(project_name, module_name)` | 导出 PX4 外部模块 |

目标决定**产物形态**，后端决定**数值语义**。`compiler.convert(model, target=NativeTarget(...))` 可以从已有 CasADi 模型直接转出 native 模型，不必重走声明期。

## 代码生成目录

| 路径 | 职责 |
| --- | --- |
| `codegen/program.py` | `BackendProgram`：生成源码、运行时函数与 CasADi 函数集的载体 |
| `codegen/capabilities.py` | `validate_backend_capabilities`：lowering 前遍历表达式树，遇到后端不支持的算子抛 `BackendCapabilityError`；可传入执行切片，只校验活根 |
| `codegen/python/numpy_lowering.py`、`casadi_lowering.py` | 各后端的算子 lower 规则 |
| `codegen/python/generator.py`、`expression_program.py`、`resources.py` | 模块组装、表达式程序与资源固化 |
| `codegen/python/templates/` | 生成模块的模板 |
| `codegen/casadi/builder.py`、`functions.py`、`native.py`、`project.py` | CasADi 函数构建、native 与 C++/PX4 工程导出 |
| `runtime/native.py` | `load_native_functions`：把编译好的扩展加载成运行时函数 |

能力检查先于生成：`BackendCapabilityError` 带着 `.code`、`.backend`、`.operation`、`.path`、`.reason`，能直接指到不支持的算子与路径，而不是等编译报一行 C++ 错误。

## 资源载荷怎么进生成代码

资源值（插值表等）留在 Python 侧：`payloads.py` 的 `PAYLOADS` 把大数组外置成 `PayloadRef`，编译时 `collect` 收集、`resolve` 还原，`codegen/python/resources.py` 把它们固化进生成模块。Rust 只接收元数据，所以 FFI 不会传大数组。

## 生成器怎么消费执行切片

Rust 计划里带着八个依赖切片：`full`、`continuous`、`dynamics`、`transition`、`start_transition`、`end_transition`、`constraint`、`observation`。每个切片记录「哪些块、每块要保留哪些表达式根」，以及该块输入端口的路由 `input_routes`；块顺序沿用原有调度顺序，所以裁切只减少计算量，不改变执行语义。

`codegen/python/generator.py` 在 `prune_unused=True` 时按活根工作：

- 把 `plan.continuous_slice` 与 `plan.constraint_slice` 里每块的 state output、input output、dynamics、next step、constraint 与 effect 根汇总成白名单，只渲染白名单内的表达式；
- 只保留被这些根（以及保留的雅可比查询）引用到的资源载荷，未被引用的资源初始化不会进生成代码；
- 雅可比查询单独判断：只有在这两个切片里仍保留 `value` 输出的块，其查询才继续作为根参与生成与能力校验；
- `prune_unused=False` 时改传 `slices=None`，按完整计划生成。

能力校验同样按活根进行：`validate_backend_capabilities(plan, backend, slices=None, jacobian_plans=())` 在收到切片时只遍历选中根里的表达式，没出现在切片里的块直接跳过，最后逐条校验保留的雅可比查询。结果是死分支上即使有后端不支持的算子也不会让编译失败，而活分支仍然带着路径报出 `BackendCapabilityError`。

`_sample_start_fn` 只消费步初更新闭包，`_finalize_fn` 消费步末更新与 observation 的联合闭包，均返回按路径索引的候选。`discrete_fn` 先保留步初候选，再用完整旧离散向量积分，端点求值后合并候选并按统一布局打包；没有阶段间的状态写回。`continuous_fn` 继续即时求值全部更新规则。即使关闭依赖裁切，步初采样与端点最终求值仍分阶段生成专用函数，不调用完整连续函数代替。

`BlockIr.next_step_sample_at` 和 `BlockProgram.next_step_sample_at` 以目标完整路径保存强类型 `SampleAt`，缺省条目为 `End`。声明、规范 IR、缓存身份、压缩计划与保存产物保留阶段。CasADi 从相同生成模块构建离散符号函数，native、批量、C++ 与 PX4 直接导出该函数，因此不依赖 Python wrapper 才能保留时序。

## 数值设置的影响面

- **积分器**：`CompilerSpec.integrator` 选择 RK 表（`integrator/tableau.py` 的 `ButcherTableau` 与注册表），影响连续模型的 `discrete_fn`。
- **依赖切片**：`CompilerSpec.prune_unused` 控制 FlyRuler 在生成前按各执行入口裁切表达式根，默认开启且进入 program 缓存键；它不禁止 NumPy、CasADi、JAX 或本机编译器各自的后端优化。消费方式见上面的[生成器怎么消费执行切片](#生成器怎么消费执行切片)。
- **dt**：进产物键，也进 `model.dt`；改 dt 会重建产物。
- **JAX 进程级设置**：平台、预分配与 64 位开关在 `jax_runtime.py`（`fr.configure_jax_runtime`），必须在编译前确定——它不进产物键，但会改变生成代码的行为。
- **Torch 设备与精度**：`TorchTarget` 的 `device`、`dtype` 通过 `Backend.options` 进产物键，只作用于该模型；加载产物时请求的 device/dtype 必须与保存时一致，否则在加载边界拒绝。
- **native 构建参数**：`build_type`、`batch_size`、`num_threads` 进产物键，批量模型还受它们约束。

## 缓存的边界

产物按内容键存储在 `artifact_dir`，后端名、后端实现标识、`dt`、integrator、SO(3) 积分方式与 `prune_unused` 都是键的一部分。因此：

- 改了 lowering 或模板，要重建（`cache_policy="rebuild"`）；
- 换后端名等于换键，旧产物不会误命中；
- 生成源码保存在 program artifact 的 `layout.json` 与源码文件里，`compiler.inspect(path)` 可回看 `kind`、`backend`、`target`、`batch_size` 与 `settings`。

## 改这一层要注意什么

- **四后端语义一致**：新增算子要同时在 NumPy、CasADi、JAX、Torch 路径实现，并在 `codegen/capabilities.py` 登记能力；只做一条路径会让模型在换后端时行为不同。
- **不要在 lowering 里做结构判断**：结构在上一步已检查完，lowering 只翻译。
- **符号路径不做真值分支**：CasADi 的表达式没有真值，JAX 路径要避免数据相关分支与动态 shape。
- **模板与生成物一致**：模板改动后重跑生成，`tests/core/codegen` 会比对行为。

## 验证

| 命令 | 覆盖 |
| --- | --- |
| `just test-python-one tests/core/codegen` | 生成代码在各后端上的行为（`tests/core/codegen`） |
| `just test` | `Backend`、`BackendSpec` 与产物归档 |
| `just _test-rust` | native 与 FFI 侧的加载路径 |

## 深入源码

[后端 lowering 与生成链](09-backend-lowering.md) 从后端 interface 追踪计划、能力检查、生成器与 target 产物。

## 相关页面

- [编译与计划](03-compile-plan.md)：生成前的检查与规划
- [运行时与产物](05-runtime-artifacts.md)：生成物如何被加载
- [扩展 core](06-extending.md)：新增后端与算子的完整清单
