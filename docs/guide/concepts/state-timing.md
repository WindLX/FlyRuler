# 混合状态与输出时序

调用 `discrete_fn(t, x, xd, u, p)` 会同时返回新的连续状态 `x_next`、新的离散状态 `xd_next`、输出 `y` 和派生量 `effects`。理解**单步内各量的计算先后顺序**，就能解释为什么十步仿真后 `xd=10` 时输出 `sample_sum` 却等于 `9`。

## 单步内的执行顺序

以步初传入的连续状态 $x_k$、离散状态 $d_k$ 和本步输入 $u_k$ 为例，一次 `discrete_fn` 调用按以下四步执行：

1. **计算 `start` 候选**：对显式声明 `sample_at="start"` 的离散更新规则，使用步初 $(t_k, x_k, d_k, u_k)$ 算出候选值（此时 $d_k$ 尚未提交）。
2. **积分连续状态**：保持离散状态为 $d_k$ 不变，按选定积分器推进连续动力学得到 $x_{k+1}$（所有 RK 子阶段共享同一个 $d_k$ 与 $u_k$）。
3. **计算 `end` 候选与端点输出**：在步末 $(t_k + \Delta t, x_{k+1}, d_k, u_k)$ 处，使用**更新后的连续状态 $x\_{k+1}$** 与**更新前的离散状态 $d_k$** 计算默认 `end` 候选、输出 `y` 和 `effects`。
4. **统一提交离散状态**：将 `start` 与 `end` 两组候选合并提交为 $d_{k+1}$ 并返回。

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

因此，**依赖连续状态的输出反映步末新值 $x\_{k+1}$，而依赖离散状态的输出反映提交前的旧值 $d_k$**。在[混合系统实作](/examples/hybrid-system)中，`sample_sum` 直接输出离散状态 `xd`，因此第 10 步返回 `xd_next=10` 的同时，`y` 中的 `sample_sum` 为 `9`。

## `sample_at="start"` 与 `"end"` 的选择

当模块需要反馈“上一主步步初锁存的历史值”（例如数字记忆元 `MotionHistory`）时，在 `fr.next_step` 上指定 `sample_at="start"`；其他控制器规则仍可保留默认 `sample_at="end"`：

```python
@fr.block
def MotionHistory() -> None:
    acceleration = fr.input("acceleration", (3,))
    history = fr.dstate("history", (3,), default=[0.0, 0.0, 0.0])
    fr.output("previous_acceleration", history)
    fr.next_step({history: acceleration}, sample_at="start")
```

标准库中的 `Memory` 块也支持通过 `MemoryConfig(sample_at="start")` 直接切换。

::: details 混合更新的形式化定义与提交后观测

设 $d_n$ 为步初旧离散状态，$S$ 与 $E$ 分别为 `sample_at="start"` 与 `"end"` 的离散更新目标集合，则：

$$
x_{n+1}=\operatorname{Flow}(t_n,x_n,d_n,u_n,p,\Delta t),\qquad
d_{n+1,i}=\begin{cases}
g_i(t_n,x_n,d_n,u_n,p),&i\in S,\\
g_i(t_n+\Delta t,x_{n+1},d_n,u_n,p),&i\in E.
\end{cases}
$$

- `start` 规则使用传入的 $x_n$，`end` 规则使用积分并投影后的 $x_{n+1}$；两类规则交叉引用离散状态时均读取 $d_n$。
- 若需要在提交之后立刻取得反映 $d_{n+1}$ 的测量值，可在 `discrete_fn` 返回后以 `(t + dt, x_next, xd_next, u_n, p)` 显式调用 `model.observe_fn`（或 `continuous_fn`）。
- 完整逐步核对示例见 `packages/fly_ruler/examples/core/discrete_sampling.py`（可用 `--backend all` 运行）。

:::

## 时间戳由调用者决定

`Recorder.record(step=..., time=..., ...)` 的步号与时间戳完全由循环显式传入，模型不会替你假定记录步前还是步后。示例通常采用**推进后记录**的约定：

```python
x, xd, y, _effects = model.discrete_fn(step * DT, x, xd, u, p)
recorder.record(step=step + 1, time=(step + 1) * DT, x=x, xd=xd, y=y, u=u)
```

这样 10 步仿真记录 10 行数据，时间从 `0.1` 到 `1.0`。如果改为步前记录，请确保时间与状态/输出保持同一基准。

## 跨后端比对原则

NumPy 返回 `ndarray`，CasADi 返回 `DM`，JAX 返回设备数组（默认 `float32`，需要高精度比对时按[选择数值后端](/guide/concepts/compilation)开启 `x64`）。使用 `model.to_numpy(...)` 转换为宿主 NumPy 数组后，三者在上述时序语义上给出完全一致的数值结果。

::: tip 检验混合系统不要只看末态连续状态

连续状态由积分决定，即使离散输出错位一拍也可能在末态连续值上看不出来。验证混合模型时，建议像[混合系统实作](/examples/hybrid-system)一样对每一步的离散状态与输出做逐拍比对。

:::

## 下一步

- [运行与变量视图](/guide/runtime/run)：了解 `observe_fn` 与 `flow_fn` 可变时长分段流
- [记录与回读](/guide/runtime/recording)：将逐拍结果落盘为 Parquet 并按路径回读
- [混合系统实作](/examples/hybrid-system)：完整可运行的十步三后端比对案例
