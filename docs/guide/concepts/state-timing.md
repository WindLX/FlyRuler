# 混合状态与输出时序

`discrete_fn(t, x, xd, u, p)` 一次调用会返回四个东西：新的连续状态、新的离散状态、本步的输出和 effects。问题出在"本步输出"上——它并不总是全部由新状态算出来的。读完这页你会知道一次调用里各步骤的先后顺序，为什么第十步会同时出现 `xd=10` 和 `sample_sum=9`，以及时间戳为什么必须由调用者决定。

## 一步之内的顺序

以调用前的连续状态 `x_k`、离散状态 `x_dk` 和本步输入 `u_k` 为例：

1. 对显式声明 `sample_at="start"` 的更新规则，在步初计算候选；仍保留旧离散状态。
2. 按积分器推进连续状态，得到 `x_(k+1)`；所有 RK 子阶段使用同一个旧离散状态和本步输入。
3. 在端点用**更新后的连续状态**和**更新前的离散状态**计算 `end` 候选、输出及 effects。省略 `sample_at` 就是 `end`。
4. 将两组候选同时组成 `x_d(k+1)`，返回连续状态、离散状态、输出和 effects。

```mermaid
sequenceDiagram
  participant Runner as 你的循环
  participant Step as discrete_fn
  Runner->>Step: t, x_k, xd_k, u_k, p
  Step->>Step: 用 x_k 与 xd_k 求 start 候选
  Step->>Step: 保持 xd_k 积分得到 x_(k+1)
  Step->>Step: 用 x_(k+1) 与 xd_k 求 end 候选和输出
  Step->>Step: 同时提交两组候选
  Step-->>Runner: x_(k+1), xd_(k+1), y, effects
```

因此，依赖连续状态的输出反映的是新值，依赖离散状态的输出反映的仍是旧值；新算出的离散状态不会在同一次调用里再代回输出表达式一次。

在[混合系统实作](../tutorials/hybrid-system.md)里，`sample_sum` 直接取 `xd`，所以第十次调用返回 `xd=10`，而这一时刻的 `sample_sum` 是 9。两个值都正确，差的这一步来自端点观测读取旧离散状态的规则。

## 历史反馈选步初采样，控制器可继续选步末

需要在本步使用上一主步步初采样的历史值时，把阶段声明在对应的 `next_step` 上。下面的记忆元每步读取输入一次，整个积分区间都输出旧值：

```python
@fr.block
def MotionHistory() -> None:
    acceleration = fr.input("acceleration", (3,))
    history = fr.dstate("history", (3,), default=[0.0, 0.0, 0.0])
    fr.output("previous_acceleration", history)
    fr.next_step({history: acceleration}, sample_at="start")
```

同一个块或系统里的其他规则可继续写 `fr.next_step({controller_state: update})`，或者显式指定 `sample_at="end"`。一条声明中的所有目标共用该阶段；需要不同阶段时拆成两条声明。阶段属于更新规则，不是模型级开关。

设 $d_n$ 为完整旧离散状态，$S$ 与 $E$ 分别是步初和步末规则的目标集合，则：

$$
x_{n+1}=\operatorname{Flow}(t_n,x_n,d_n,u_n,p,\Delta t),\qquad
 d_{n+1,i}=\begin{cases}
g_i(t_n,x_n,d_n,u_n,p),&i\in S,\\
g_i(t_n+\Delta t,x_{n+1},d_n,u_n,p),&i\in E.
\end{cases}
$$

步末候选不会读取步初候选；两类表达式交叉引用离散状态时也只读 $d_n$。步初采样使用传入的 `x_n`，不会额外执行步初约束；步末采样使用 `flow_fn` 已完成段末约束的 `x_(n+1)`。输出及 effects 始终在端点使用旧离散状态求值，不随候选采样阶段改变。

例如 $\dot{x}=h$、$g=x$，初值 $x_0=1,h_0=0$，步长为 1：`start` 的主节点轨迹为 `1, 1, 2, 3`，默认 `end` 为 `1, 1, 2, 4`。每步都是常导数，差别来自反馈采样阶段而非 RK 积分误差。

`continuous_fn(t, x, xd, u, p).xd_next` 仍是给定时刻所有更新表达式的即时求值，不按阶段筛选，也不提交状态。需要提交后的测量时，在 `discrete_fn` 返回后以 `(t+dt, x_next, xd_next, u_n, p)` 显式调用 `continuous_fn`，读取其 `y/effects`；不要把再次返回的 `xd_next` 当作第二次提交。本步求值结束后再切换下一步输入 `u_(n+1)`。

完整可执行的混合规则示例见 `packages/fly_ruler/examples/core/discrete_sampling.py`；在工作区根运行以下命令，可逐步核对两条轨迹和提交前输出：

```bash
python packages/fly_ruler/examples/core/discrete_sampling.py --backend all
```

标准库记忆元可直接用 `MemoryConfig(sample_at="start")`，默认仍是 `"end"`。这些规则随模型保存、加载及 native/C++/PX4 导出保留。

## 时间戳由调用者决定

执行函数不写文件、不维护时间轴，也不替你判断应当记录步前还是步后。`Recorder.record(step=..., time=..., ...)` 里的 `step` 与 `time` 完全由你提供，示例的循环写法是：

```python
x, xd, y, _effects = model.discrete_fn(step * DT, x, xd, u, p)
recorder.record(step=step + 1, time=(step + 1) * DT, x=x, xd=xd, y=y, u=u)
```

也就是记录**推进之后**的状态，时间为 `t+dt`，并且不写入初始状态行，所以十步得到十行、时间从 0.1 到 1.0。如果你改为在推进前记录，时间和数值都要一起对应步前，否则同一份文件里会混进两套时间基准。做对比实验时，先确认两边用的是同一种约定。

## 一拍内的可变时长流

固定步进的 `discrete_fn` 把连续推进和端点更新绑在一起。需要在一拍内改变流时长或切换命令时，用 `model.flow_fn(t0, x, xd, u, p, duration_s)` 单独推进连续状态：它返回新的 `x`，保持传入的 `xd` 不变，也不返回输出。没有 `start` 规则时，一次 `discrete_fn` 等价于一次 `flow_fn(..., dt)` 后接一次端点求值；存在 `start` 规则时，还需在流开始前保留步初候选，并在端点与 `end` 候选统一提交。

于是可以把一拍拆成两段：先用 $u_{k-1}$ 从 $t_0$ 推进 $\tau$，再用 $u_k$ 从 $t_0+\tau$ 推进 $\Delta-\tau$。两段读同一个旧离散状态 $\chi_k$，对于全部采用 `end` 的更新规则，端点再用 `continuous_fn(t0+Δ, x_(k+1), χ_k, u_k, p)` 求测量与唯一一次 $\chi_{k+1}$；若混用 `start/end`，调用方需要分别保留候选并按规则合并，不能将所有更新一起取端点值。数字状态因此每拍恰好更新一次，非自治动力学里的 `fr.time()` 在第二段取到绝对时间 $t_0+\tau$。

时长为零时 `flow_fn` 严格返回输入状态：不求动力学，也不做段末投影，可以直接表达零延迟。完整可运行的两段示例见[运行模型教程](../components/core/04-run.md)。这段组合发生在运行期的两个连续流之间，不构成编译采样图，也没有替你锁存命令或调度整拍。

## 各后端只改变数组表示

NumPy 返回 `ndarray`，CasADi 返回 `DM`，JAX 返回设备数组；用 `model.to_numpy(...)` 转成宿主 NumPy 后可比较，形状规则见[记录与回读](../runtime/recording.md)。表示上的差异不会改变上面的时序：示例为用 `atol=1e-12`、`rtol=0` 严格核对逐步结果，显式让 JAX 使用 CPU x64。JAX 平常默认 float32；转成 NumPy float64 也不会恢复 float32 计算中已经舍入的精度。

只比较最后一步的连续状态是抓不住问题的：连续状态由积分决定，离散输出错位了它照样对得上。要覆盖这条规则，就得像示例那样对每一步的每个量都做独立比对——手推递推提供了独立依据，记录与回读则保证数据在落盘往返之后没有变形。

## 相关页面

- [声明式建模](modeling.md)：`next_step` 与 `output` 的声明方式
- [编译与后端](compilation.md)：`dt`、积分器与后端选择
- [运行与变量视图](../components/core/04-run.md)：`flow_fn` 与两段物理流
- [记录与回读](../runtime/recording.md)：记录哪些量、怎样读回
- [混合系统实作](../tutorials/hybrid-system.md)：完整可运行的十步比对
