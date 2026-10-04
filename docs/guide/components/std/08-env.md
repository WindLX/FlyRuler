# 编译模型的环境接口

对应主题：`fly_ruler_std.runtime.env`。对应示例：`packages/fly_ruler/examples/std/env.py`。环境包装器把一个已编译模型变成 `reset` / `step` 接口；它不负责 reward、done、episode 长度、策略或 Gym 注册。

## NumPy 单环境

先像普通模型一样构造并编译系统，再把 NumPy `CompiledModel` 交给 `NumpyEnv`。NumPy 环境适合本地仿真与控制逻辑验证，不需要安装 JAX，也不需要 RL 算法包。

<<< @/../packages/fly_ruler/examples/std/env.py#08-env-1-model

`reset()` 返回包含状态、输出和效应的 `State`；随后每次 `step(state, u)` 推进一个模型离散步，并返回 `(新状态, info)`。`info["effects"]` 是本步模型效应。环境不会替调用者处理 episode，也不会在 `step` 前隐式重置。

## 初值、输入与附加状态

省略 `reset` 参数时，连续和离散状态分别使用模型视图的 `x.build()`、`xd.build()` 默认值，参数使用 `p.default()`，输入使用零向量。需要覆盖时传入与变量布局匹配的数组；`custom_data` 可携带模型外的数组状态，并会在后续 `step` 中原样保留。

<<< @/../packages/fly_ruler/examples/std/env.py#08-env-2-reset

初始状态中的 `y` 和 `effects` 来自 `reset` 时对模型连续函数的求值。每一步都返回新 `State`，因此调用者应显式接住它。`State` 是冻结的 dataclass，字段不能重新绑定；数组和 `custom_data` 字典仍可变，环境不做深拷贝，`step` 会沿用同一个 `custom_data` 引用。调用者负责管理这些对象的修改与所有权。

## 推进一步

`step(state, u)` 使用输入向量推进一个离散步。调用者显式传入当前状态并接住新状态；模型输出和效应写入新 `State`，效应也通过 info 字典返回。

<<< @/../packages/fly_ruler/examples/std/env.py#08-env-3-step

## JAX 与向量化

将 JAX 模型包装为 `JaxEnv` 后，可将状态和动作送入 `jax.jit`；需要批量执行时，`JaxVectorizedEnv` 使用 JAX 向量化模型函数。默认数值精度为 float32；只有确实需要更高精度时，才由应用显式启用 JAX x64，并在启用后构造模型与环境。环境示例不覆盖调用方的 JAX 精度配置。

向量环境具有固定批大小 `B`：状态与动作数组形状分别为 `(B, n)`，即使 `B=1` 也保留批次轴。批量 `reset` 的 `x`、`xd`、`p` 默认按样本重复对应模型默认值，`u` 默认是零矩阵；显式覆盖数组应包含完整批次维。`t` 与 `step_count` 是所有样本共享的标量。

<<< @/../packages/fly_ruler/examples/std/env.py#08-env-4-batch-jax

## CasADi 转 native

CasADi 环境把符号模型转换为 native NumPy 执行，因此状态与输出是 NumPy 数组。标量环境用 `CasADiEnv`，批量环境用 `CasADiVectorizedEnv`；批量执行依赖本机 C++ 编译工具链。转换目标与编译器可通过构造参数显式传入。

<<< @/../packages/fly_ruler/examples/std/env.py#08-env-5-batch-casadi

## PyTorch 环境：保留计算图

用 `fr.targets.torch` 或 `fr.targets.TorchTarget(device="cuda", dtype="float64")` 编译的模型交给 `TorchEnv`，状态与动作都是 `torch.Tensor`，连续多步 `step` 之间保留自动微分依赖。设备与精度跟着模型走，构造环境时不需要任何进程级配置；同一进程里可以同时跑 CPU/float32 与 CUDA/float64 两个环境。

```python
import torch
import fly_ruler_core as fr
from fly_ruler_std.runtime.env import TorchEnv

model = fr.Compiler(fr.CompilerSpec(dt=0.1)).compile(
    Root.build("Root"), target=fr.targets.TorchTarget(dtype="float64")
)
env = TorchEnv(model)
state = env.reset()
command = torch.tensor([1.0], dtype=torch.float64, requires_grad=True)
for _ in range(10):
    state, _ = env.step(state, command)
torch.autograd.backward(state.y.sum())  # 十步展开后的梯度（多分量输出先聚合成标量）
```

需要并行推进时，`TorchVectorizedEnv(model, num_envs=B)` 复用模型的固定批大小视图（`model.batched(batch_size=B)`），状态与动作形状是 `(B, n)`，`t` 与 `step_count` 仍是共享标量。换 `B` 只是换一个视图，不重新编译，也不触发 PyTorch 侧重编译；整批轨迹仍然可以一起对外层参数求导。记录时把张量直接交给 `Recorder` 即可，记录边界会断开计算图转成宿主数组，不影响求导路径上的张量。

## 职责边界与选择

| 需求 | 选择 | 边界 |
| --- | --- | --- |
| CPU 上逐步推进和检查结果 | `NumpyEnv` | NumPy 数组；不需要 JAX 或 RL 算法依赖 |
| JIT 或 JAX 数组计算 | `JaxEnv` | 构造 JAX 环境需要安装 JAX extras；默认 float32 |
| 多个相同模型并行推进 | `JaxVectorizedEnv`、`TorchVectorizedEnv` 或 `CasADiVectorizedEnv` | 固定 `B`，共享标量时间和步数 |
| CasADi 模型的 native 执行 | `CasADiEnv` 或 `CasADiVectorizedEnv` | 转换到 NumPy 执行；需要 C++ 工具链 |
| 沿 rollout 反向传播（MPC、策略梯度） | `TorchEnv` 或 `TorchVectorizedEnv` | 需要 torch extras；设备与精度随模型走，计算图跨步保留 |

`State` 只保存模型状态、当前输入、输出、效应和可选 `custom_data`。`reward`、`done`、episode 管理、rollout 和策略属于 RL 应用；这些环境包装器也不会注册 Gym 环境。需要 RL 算法时，再安装并使用 `fly-ruler-rl`。

## 这一章用到的 API

- [环境接口](/api/std/runtime/env/index)：`State`、`FlyRulerEnv`、`FlyRulerVectorizedEnv` 与后端环境构造器
- [运行与变量视图](/guide/components/core/04-run)：编译模型、变量布局与后端
- [安装与环境](/guide/installation)：`fly-ruler` extras 与 `fly-ruler-rl` 算法包
