# 混合状态与输出时序

`discrete_fn(t, x, xd, u, p)` 一次调用会返回四个东西：新的连续状态、新的离散状态、本步的输出和 effects。问题出在"本步输出"上——它并不总是全部由新状态算出来的。读完这页你会知道一次调用里各步骤的先后顺序，为什么第十步会同时出现 `xd=10` 和 `sample_sum=9`，以及时间戳为什么必须由调用者决定。

## 一步之内的顺序

以调用前的连续状态 `x_k`、离散状态 `x_dk` 和本步输入 `u_k` 为例：

1. 先按积分器推进连续状态，得到 `x_(k+1)`。
2. 再用**更新后的连续状态**和**更新前的离散状态**计算离散状态更新与输出。
3. 返回 `x_(k+1)`、`x_(k+1)` 对应的输出 `y`、以及这一步的离散状态 `x_d(k+1)`。

```mermaid
sequenceDiagram
  participant Runner as 你的循环
  participant Step as discrete_fn
  Runner->>Step: t, x_k, xd_k, u_k, p
  Step->>Step: 积分得到 x_(k+1)
  Step->>Step: 用 x_(k+1) 与 xd_k 求输出和离散更新
  Step-->>Runner: x_(k+1), xd_(k+1), y, effects
```

因此，依赖连续状态的输出反映的是新值，依赖离散状态的输出反映的仍是旧值；新算出的离散状态不会在同一次调用里再代回输出表达式一次。

在[首个完整任务](../quickstart.md)里，`sample_sum` 直接取 `xd`，所以第十次调用返回 `xd=10`，而这一时刻的 `sample_sum` 是 9。两个值都正确，差的这一步来自上面第二条规则。

## 时间戳由调用者决定

执行函数不写文件、不维护时间轴，也不替你判断应当记录步前还是步后。`Recorder.record(step=..., time=..., ...)` 里的 `step` 与 `time` 完全由你提供，示例的循环写法是：

```python
x, xd, y, _effects = model.discrete_fn(step * DT, x, xd, u, p)
recorder.record(step=step + 1, time=(step + 1) * DT, x=x, xd=xd, y=y, u=u)
```

也就是记录**推进之后**的状态，时间为 `t+dt`，并且不写入初始状态行，所以十步得到十行、时间从 0.1 到 1.0。如果你改为在推进前记录，时间和数值都要一起对应步前，否则同一份文件里会混进两套时间基准。做对比实验时，先确认两边用的是同一种约定。

## 一拍内的可变时长流

固定步进的 `discrete_fn` 把连续推进和端点更新绑在一起。需要在一拍内改变流时长或切换命令时，用 `model.flow_fn(t0, x, xd, u, p, duration_s)` 单独推进连续状态：它返回新的 `x`，保持传入的 `xd` 不变，也不返回输出。一次 `discrete_fn(..., dt)` 等价于一次 `flow_fn(..., dt)` 后接一次端点求值。

于是可以把一拍拆成两段：先用 $u_{k-1}$ 从 $t_0$ 推进 $\tau$，再用 $u_k$ 从 $t_0+\tau$ 推进 $\Delta-\tau$。两段读同一个旧离散状态 $\chi_k$，端点再用 `continuous_fn(t0+Δ, x_(k+1), χ_k, u_k, p)` 求测量与唯一一次 $\chi_{k+1}$。数字状态因此每拍恰好更新一次，非自治动力学里的 `fr.time()` 在第二段取到绝对时间 $t_0+\tau$。

时长为零时 `flow_fn` 严格返回输入状态：不求动力学，也不做段末投影，可以直接表达零延迟。完整可运行的两段示例见[运行模型教程](../components/core/04-run.md)。这段组合发生在运行期的两个连续流之间，不构成编译采样图，也没有替你锁存命令或调度整拍。

## 各后端只改变数组表示

NumPy 返回 `ndarray`，CasADi 返回 `DM`，JAX 返回设备数组，PyTorch 返回 Tensor；用 `model.to_numpy(...)` 转成宿主 NumPy 后可比较，形状规则见[记录与回读](../runtime/recording.md)。表示上的差异不会改变上面的时序：示例为用 `atol=1e-12`、`rtol=0` 严格核对逐步结果，显式让 JAX 使用 CPU x64。JAX 平常默认 float32；转成 NumPy float64 也不会恢复 float32 计算中已经舍入的精度。

只比较最后一步的连续状态是抓不住问题的：连续状态由积分决定，离散输出错位了它照样对得上。要覆盖这条规则，就得像示例那样对每一步的每个量都做独立比对——手推递推提供了独立依据，记录与回读则保证数据在落盘往返之后没有变形。

## 相关页面

- [声明式建模](modeling.md)：`next_step` 与 `output` 的声明方式
- [编译与后端](compilation.md)：`dt`、积分器与后端选择
- [运行与变量视图](../components/core/04-run.md)：`flow_fn` 与两段物理流
- [记录与回读](../runtime/recording.md)：记录哪些量、怎样读回
- [首个完整任务](../quickstart.md)：完整可运行的十步比对
