# 运行与变量视图

编译出来的 `CompiledModel` 是一组打包好的数值函数，加上一层按名字和路径寻址的变量视图。运行期的工作基本就是这三件事：把初值、参数和输入装进平坦向量，调用函数推进模型，再把结果按路径读回来。

对应示例：`packages/fly_ruler/examples/core/runtime.py`（对应当前示例目录里的 `core.runtime` 主题）。

## 最小可运行

先看一个带向量状态、effects 与约束的块：

<<< @/../packages/fly_ruler/examples/core/runtime.py#04-run-1

`fr.math.stack([...])` 把两个标量拼成向量，`fr.constrain({state: state})` 在这里是恒等约束（示例用它演示约束通道），`fr.effects(energy=...)` 声明一个派生量。编译与一次调用：

<<< @/../packages/fly_ruler/examples/core/runtime.py#04-run-2

这几个函数的分工是固定的：

| 函数 | 返回 | 用途 |
| --- | --- | --- |
| `model.discrete_fn(t, x, xd, u, p)` | `DiscreteResult(x_next, xd_next, y, effects)` | 推进一步，同时更新连续状态与离散状态 |
| `model.continuous_fn(t, x, xd, u, p)` | `ContinuousResult(xdot, xd_next, y, effects)` | 计算导数、离散候选、输出和效应，不推进或提交状态 |
| `model.observe_fn(t, x, xd, u, p)` | 当前输出 `y` | 只求输出及其依赖，不计算无关动力学、离散候选和效应 |
| `model.flow_fn(t, x, xd, u, p, duration_s)` | 新的连续状态 `x_next` | 按运行时时长推进连续状态，离散状态保持不变 |
| `model.constrain_fn(t, x, xd, u, p)` | 投影后的状态 | 单独施加 `fr.constrain` 声明的约束 |

四个参数向量的顺序不能记错：完整路径寻址用 `{"Root::force": [1.5]}` 这样的字典构造输入，参数用 `model.p.default()` 取默认值向量，离散状态没有声明时 `model.xd.build()` 给出空向量。

连续状态和离散状态可分别在 `fr.state(..., default=...)`、`fr.dstate(..., default=...)` 中声明默认初态。`model.x.build()` 与 `model.xd.build()` 会采用这些值；向 `build({...})` 提供的值优先覆盖默认，未声明默认的状态仍填零。初态不是运行参数，也不会在每次推进时重新应用；符号视图、批量视图和保存后恢复的模型遵循同一规则。

## 只需要测量时，直接调用纯观测

绘图、端点测量或外部求解器只需要输出时，使用 `model.observe_fn(t, x, xd, u, p)`。返回数组沿用 `model.y` 的布局，可用 `model.y.read(...)` 按路径读取。它不包装 `continuous_fn(...).y`：后者已经执行整个函数，取出一个返回项不会取消其他计算。

<<< @/../packages/fly_ruler/examples/core/runtime.py#observe

观测严格使用传入的时间、状态、离散状态、输入和参数，不自动积分、约束投影或提交 Memory。调用方需要新端点输出时，先完成推进，再传入新状态、正确的端点时间和该端点所需输入；由状态计算的查询也会随新状态重新求值。输出自身依赖的数学表达式（包括显式声明的 Jacobian）仍会计算。

普通 NumPy/CasADi/JAX/Torch 模型及 native/batch 使用同一契约；CasADi 的 `model.sx.observe_fn`、`model.mx.observe_fn` 可继续组合求导，Torch 批量入口保留梯度。新归档保存此入口，旧归档仍可使用原有函数；缺少纯观测能力时访问 `observe_fn` 明确报错，应从声明重新编译，不会退回完整连续函数。独立 C++ 和 PX4 导出类对应 `FlyRulerModel::observe(..., y)`。

## 可变时长物理流

`model.flow_fn(t0, x, xd, u, p, duration_s)` 按运行时给定的时长推进连续状态并返回新的 `x`，保持离散状态不变，也不返回输出。固定步进 `model.discrete_fn(t0, x, xd, u, p)` 保留步初候选，按 `model.dt` 执行物理流，再求步末候选与端点输出，最后统一返回新离散状态。没有 `start` 规则时，候选全部在端点求值。

阅读这段之前先记住三条约束：

- 时长非负是调用前提。`flow_fn` 不自动细分，也不会替你校正负时长，越界输入的行为不在契约内。
- 时长为零时严格恒等：直接返回传入的 `x`，既不求动力学，也不做段末约束投影，因此可以用来表达零延迟。
- 非零时长在段末执行一次 `fr.constrain` 声明的投影；`flow_fn` 只读入 `xd` 而从不提交它，数字状态始终由调用方决定何时更新。

底层实现复用的是编译时选定的同一个积分器：`discrete_fn` 里的 tableau 步骤被原样换成运行时时长，SO(3) 状态继续走声明的 `rkmk` 或 `projected` 群更新，而不是把存储坐标当欧氏向量相加。

## 把一拍拆成两段物理流

需要一拍内的可变延迟 $\tau$ 时，最直接的做法是用两次 `flow_fn` 把 $\Delta$ 拆成 $\tau$ 与 $\Delta-\tau$：第一段用旧命令从 $t_0$ 推进 $\tau$，第二段用新命令从 $t_0+\tau$ 推进 $\Delta-\tau$。下面的例子全部使用默认 `end` 规则：两段读取**同一个旧离散状态**，端点再用 `continuous_fn` 在 `t0+Δ` 求测量与唯一一次下一离散状态。若混用 `start/end`，调用方还需保留步初候选并按规则合并，详见[混合状态与输出时序](/guide/concepts/state-timing)。

<<< @/../packages/fly_ruler/examples/core/flow.py#04-run-flow-1

<<< @/../packages/fly_ruler/examples/core/flow.py#04-run-flow-2

第二段从 $t_0+\tau$ 开始，所以非自治动力学里的 `fr.time()` 取到的是绝对时间，而不是重新从 $t_0$ 计时。两段的中间状态不写回离散状态，两段各自在段末做一次投影，所以手写参考解也要按同样顺序逐段投影。

这两段推进是运行期把两个连续流组合起来的结果：`flow_fn` 不持有数字状态、不排定整拍顺序，也不新增系统类型或编译采样图。命令的锁存、两段读同一旧数字状态、端点只提交一次，都发生在你的循环里，而不是由 `flow_fn` 替你完成。

## 为历史反馈选择步初采样

在 `next_step` 上指定 `sample_at="start"` 可在步初采样历史候选，其他规则继续采用默认 `end`。两类候选在积分完成后同时提交，返回输出仍使用旧离散状态：

<<< @/../packages/fly_ruler/examples/core/discrete_sampling.py#sampling-rules

完整例子用 RK4、1 s 主步长得到 `start` 轨迹 `[1, 1, 2, 3]` 和 `end` 轨迹 `[1, 1, 2, 4]`，并逐步检查候选与旧历史输出。在工作区根运行：

```bash
python packages/fly_ruler/examples/core/discrete_sampling.py --backend all
```

端点观测、输入保持和手工组合 `flow_fn` 的规则见[混合状态与输出时序](/guide/concepts/state-timing)。

## 变量视图与元数据

`x`、`xdot`、`xd`、`u`、`p`、`y`、`effects` 都是变量视图，接口一致：

| 成员 | 说明 |
| --- | --- |
| `keys`、`names`、`total_size` | 全部路径、全部变量名与平坦向量长度 |
| `build({...})` | 按路径或 `VariableInfo` 构造平坦向量，未给出的项用默认值或零填充 |
| `read(flat, by="path")` | 把平坦向量拆回字典；不传 `by="path"` 时按变量名索引 |
| `info(path)`、`view[path]` | 取单个变量的 `VariableInfo` |
| `resolve(name)`、`slice_for(path)` | 由变量名查路径列表、由路径查切片 |
| `layout_rows()` | 遍历全部变量的元数据 |

`VariableInfo` 上带着 `name`、`path`、`dim`、`unit`、`description`、`start`、`stop`、`size`、`slice`、`has_default`、`manifold`、`representation`——声明时写的单位与描述会一路保留到这里，界面与记录文件直接复用它们。模型层面还有一批直接的读数：`model.backend.name`、`model.dt`、`model.n_x` / `n_xd` / `n_xdot` / `n_u` / `n_p` / `n_y` / `n_e`，以及 `model.param_defaults`、`model.state_pairs`、`model.settings`、`model.optimization`、`model.artifact`。`model.settings.prune_unused` 与只读的 `model.optimization` 报告说明这份生成代码保留了多少计算，详见[编译与后端](03-compile.md#依赖裁切与优化报告)。

## 模型自省与 CasADi 符号视图

`model.description` 给出模型名、执行顺序与各变量空间的描述，`ModelDescription.from_plan(model.inspect.raw_plan, name=...)` 能从计划重建同一份描述；`model.provenance` 说明这个模型是哪个后端、哪份 artifact 键产出的，`model.inspect` 暴露 sources、program_sources、system_ir、raw_plan、runtime_files 与 assets，`model.dump()` 打出一份完整快照。排查「跑的是不是我以为的那份东西」时先看这些。

CasADi 后端额外提供 `model.sx` 与 `model.mx` 两个符号视图：它们的 `x` / `u` / `p` 视图可以 build 出 `ca.SX.sym(...)` / `ca.MX.sym(...)` 符号量，再调用同一套 `discrete_fn` / `continuous_fn` / `constrain_fn` / `flow_fn`，用来做线性化、求解器集成或把它嵌进更大的 CasADi 图。`model.functions` 与 `model.function_set` 则给出更底层的函数对象（`numeric`、`sx`、`mx`、`continuous`、`constrain`、`discrete`、`flow`）。

## PyTorch 模型的求导与批量视图

PyTorch 后端（`fr.targets.torch` 或 `fr.targets.TorchTarget(device=..., dtype=...)`）的返回值是普通 `torch.Tensor`，保留自动微分依赖。连续多步推进、`fr.jacobian` 声明的系统 Jacobian 与插值表都参与计算图，因此可以在模型外面直接接 PyTorch 自己的求导工具，不需要 `torch.compile`。`fr.targets.torch` 默认 CPU、float32；下面的例子要拿 float64 梯度，所以显式用 `TorchTarget(dtype="float64")` 编译，而不是沿用本章开头的 CasADi 模型：

```python
import torch
import fly_ruler_core as fr

model = fr.Compiler(fr.CompilerSpec(integrator="rk4", dt=0.01)).compile(
    SpringMassSystem.build("Root"), target=fr.targets.TorchTarget(dtype="float64")
)
force = torch.tensor([1.5], dtype=torch.float64, requires_grad=True)
result = model.discrete_fn(0.0, model.x.build(), model.xd.build(), force, model.p.default())
torch.autograd.backward(result.y.sum())  # 多分量输出先聚合成标量
print(force.grad)  # 输出对 `Root::force` 的梯度
```

`model.to_numpy(...)` 会先断开计算图再同步到主机，所以记录与断言不会意外持有梯度；需要梯度时继续使用后端原生张量。

需要一次推进多份样本时，用 `model.batched(batch_size=B)` 得到固定批大小的批量视图：它复用同一份编译函数，每个模型实例占一行。`x`、`xd` 按 `(B, *dim)` 逐行给出；`u`、`p` 可以给共享的一行 `(D,)`，也可以逐行 `(B, D)`；`t0` 接受共享标量或逐行 `(B, 1)`。批大小只是视图参数，换 `B` 不重新编译；PyTorch 视图保持自动微分依赖，整批结果可以一起对外层参数求导。native 批量扩展（`NativeBatchTarget`）是另一条路：批大小固定在编译产物里，执行在 C++ 扩展上，按需要选择。

## 边界与常见坑

| 现象 | 先查什么 |
| --- | --- |
| 结果全零 | `build` 里没给的项用默认值或零填充；确认路径写对，尤其是块内变量要带实例前缀 |
| 路径拼错 | 用 `model.x.keys` 打印真实路径，再对照 `Root::u`（根）与 `Root.plant::state`（块内）的规则 |
| 参数没生效 | 参数要用 `model.p.build({...})` 覆盖默认值；直接传 `model.p.default()` 就是全默认 |
| 想按变量名取值 | `read(x)` 不带 `by="path"` 时按名字索引；两种索引方式不要混用 |
| 返回的数组类型不对 | 各后端数组类型不同，用 `model.to_numpy(...)` 转成宿主 NumPy 再断言或画图 |
| 不知道跑的是哪份产物 | 看 `model.provenance`（kind/backend/key）与 `model.artifact`、`model.inspect` |
| 需要符号量 | 用 CasADi 后端的 `model.sx` / `model.mx` 视图，不要对数值数组做符号运算 |
| PyTorch 梯度丢失 | 中间经过 `to_numpy(...)` 会断开计算图；求导路径上保持原生张量 |
| 批量视图形状报错 | `x` / `xd` 逐行 `(B, D)`，`u` / `p` 可共享一行或逐行，`t0` 是标量或 `(B, 1)`；换 `B` 用 `batched(batch_size=...)` 重新取视图即可 |

## 这一章用到的 API

- [运行期与变量视图](/api/core/runtime/index)：`CompiledModel`、`VariableView`、`VariableInfo`、`ModelDescription`
- [批量运行](/api/core/runtime/index)：`BatchModel`、`BatchVariableView`
- [运行期返回值](/api/core/runtime/index)：`DiscreteResult`、`ContinuousResult`
- [API 参考总览](/api/core/index)：模块级导出与别名
- [编译产物](/api/core/artifacts/index)：`model.artifact` 与 inspect 结果
