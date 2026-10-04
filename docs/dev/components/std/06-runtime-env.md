# 环境包装与后端适配

`runtime/env/` 将编译模型包装成显式传递状态的单步环境；循环与记录分别由其他运行时工具负责。

## 状态与资源边界

`runtime/env/` 提供 `State`、`FlyRulerEnv`、`FlyRulerVectorizedEnv` 与 NumPy、JAX、CasADi/native、Torch 后端的构造器。其职责是把已编译模型的默认状态、单步推进结果和 effects 封装为 `reset` / `step` 接口；reward、done、episode 策略、rollout 与 Gym 注册属于上层 RL 应用，不进入该子包。内部 `EnvironmentRuntime` 只连接模型执行函数、变量布局、默认值、时间步长和可选资源所有者，不是公开入口。

后端构造器分别位于 `env/numpy.py`、`env/jax.py`、`env/casadi.py` 与 `env/torch.py`，共享状态和通用适配逻辑由 `env/base.py` 维护。NumPy 环境不导入 JAX；JAX 依赖在构造 JAX 环境时加载并把 `State` 注册为 PyTree；CasADi 环境将符号模型转换为 native NumPy 执行，批量构造依赖 C++ 工具链；Torch 环境惰性导入 torch，直接执行 `TorchModel`，连续多步保留自动微分依赖。转换得到的 native 模型运行时持有临时模块目录的所有者，因此目录随环境运行时存活。

### 环境状态流

`reset(x=None, xd=None, p=None, u=None, custom_data=None)` 创建一次新的状态：缺省 `x`、`xd` 分别由 `model.x.build()`、`model.xd.build()` 构造，缺省 `p` 来自 `model.p.default()`，`u` 为零；批量包装器将这些默认向量按环境数重复为 `(B, n)` 布局，时间和步数仍为共享标量。它用 `t=0` 调用连续函数计算初始 `y` 与 `effects`，再将这些值及输入写入 `State`。

`step(state, u)` 将当前时间、状态、离散状态、输入和参数交给 `discrete_fn`，用结果构造新的 `State`，递增步数并将时间加上 `dt`；返回的 info 只含本步 `effects`。包装器不持有可变 episode 状态，不隐式 reset，也不复制 `custom_data`。`State` 是 `frozen=True` dataclass，限制字段重新赋值但不深度冻结数组或字典；`step` 将同一 `custom_data` 对象引用带到新状态，由调用者管理其修改与所有权。

JAX 构造器惰性导入 JAX 并显式注册 `State.tree_flatten` / `tree_unflatten`，让状态本身可作为 `jax.jit`、`jax.vmap` 的输入输出。NumPy 导入路径保持无 JAX 依赖。批量 JAX 包装用 `jax.vmap` 适配单环境模型函数；CasADi 批量包装则将 CasADi 模型转换为 native `BatchModel`，把 native 模型的临时目录所有权交给环境运行时；Torch 批量包装调用 `TorchModel.batched(batch_size=num_envs)` 复用标量编译函数的固定批视图，换 `num_envs` 不重新编译。

| 模块            | 内容                                                     |
| --------------- | -------------------------------------------------------- |
| `env/base.py`   | `State`、单步与批量基类、后端无关运行时和默认状态流      |
| `env/numpy.py`  | 直接包装 NumPy `CompiledModel`，不加载 JAX               |
| `env/jax.py`    | 惰性加载 JAX，构造单环境或经 `vmap` 包装的定长批次       |
| `env/casadi.py` | 转换为 native NumPy 模型，并由运行时持有临时模块目录     |
| `env/torch.py`  | 直接执行 `TorchModel`，批量包装复用 `batched` 固定批视图 |

## State 的结构与所有权

`State` 保存 `(step_count, t, x, xd, p, u, y, effects, custom_data)`。单环境的变量字段是 `(D,)`，向量环境是 `(B, D)`；时间与步数是各后端的共享标量，不是每个环境独立的 `(B,)` 计数。即使 `B=1`，变量字段仍保留批次轴。

`reset` 使用 `EnvironmentRuntime` 提供的默认状态构造函数，而不是根据 std 块类型自行猜测初值。输入默认零向量，参数默认值由模型取得。`reset` 用初始状态调用连续函数生成 y/effects，但不会把返回的 `xd_next` 当作新的离散状态；初始化不是一次离散推进。

`step` 将旧状态和本次输入交给离散函数，构造一个新的 State，保留参数与 custom_data 引用。输出时序沿用模型的执行契约，不能仅凭新 State 的 t 认定所有返回量都在该时刻重新求值。调用方持有多份 State 时，仍需管理底层可变数组与字典的共享。

## PyTree 与批量运行时

`tree_flatten` 将字段按固定顺序交给 JAX，以 `has_custom_data` 作为静态结构标记；custom_data 为 None 时在 children 中传入空字典，`tree_unflatten` 再依据标记恢复 None。修改字段次序时两端必须同步，否则可能得到形状合法但语义错位的状态。

`EnvironmentRuntime` 汇集 description、continuous_fn、discrete_fn、backend、默认向量工厂、后端 scalar 构造、dt、可选 batch_size 和 owner。它是内部适配对象：单环境包装拒绝有 batch_size 的运行时，向量包装检查 batch_size 与 num_envs 一致。

JAX 批量运行时将单环境函数 vmap 化，CasADi 批量运行时使用固定批大小的 native 模型，Torch 批量运行时使用模型的固定批视图。它们满足同一 State interface，但执行 adapter 与资源要求不同；不能从一种实现外推另一种也支持动态批大小。

## 从后端构造器追踪一次 reset/step

路径相对 `packages/fly_ruler/python/fly_ruler_std/runtime/`：

| 阅读顺序 | 入口 | 核对内容 |
| --- | --- | --- |
| 1 | `env/numpy.py`、`env/jax.py`、`env/casadi.py`、`env/torch.py` | 输入模型、backend 限制、num_envs 与目标转换 |
| 2 | `env/base.py` 的运行时构造函数与 `EnvironmentRuntime` | 默认值工厂、函数集合和资源 owner |
| 3 | `FlyRulerEnv.reset` / `FlyRulerVectorizedEnv.reset` | 零输入、声明初值、初始观测、批次轴 |
| 4 | 两种包装器的 `step` | 旧 t 输入、新状态构造、info 和对象引用 |
| 5 | core 的 `runtime/functions.py` 与 `runtime/batch.py` | 执行返回语义与批量 ABI |

## 修改入口与验证

修改 `State` 的字段时同步 PyTree 展平与恢复；修改默认值或批量形状时同步各后端的构造器。资源所有权必须覆盖 native 函数使用的整个生命周期。

在 `packages/fly_ruler/` 执行 `just test-python-one tests/std/runtime/test_env.py`；教学入口是 `examples/std/env.py`。

## 相关页面

- [运行时导览](03-runtime.md)
- [环境接口（用户手册）](/guide/components/std/08-env)
- [环境 API](/api/std/runtime/env/index)
