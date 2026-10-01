# 首个完整任务：混合系统、记录与回读

这个任务把建模、编译、执行、数值验收、记录和回读连起来。模型很小，但包含连续与离散状态，足以说明日常范式及容易误解的输出时序。

完成任务后，你应能解释每个数组的来源、每行记录的时间、为什么 `xd=10` 而 `sample_sum=9`，并能检查拓扑、查结果、定位错误。

## 模型和输入

连续状态 x 满足一阶动力学，离散状态 xd 每步累计输入：

$$
\dot{x}=-x+g u,\qquad x_{d,k+1}=x_{d,k}+u_k.
$$

设 `g=2`、`u=1`、`x_0=1`、`xd_0=0`，使用 Euler、`dt=0.1`，推进十步。变量均为无量纲教学量，时间按秒计；position 是示范名称，不代表实际长度。

| 变量     | 完整路径           | 声明 shape | 本任务的值  |
| -------- | ------------------ | ---------- | ----------- |
| 连续状态 | `Root.plant::x`    | `(1,)`     | 初始 1      |
| 离散状态 | `Root.plant::xd`   | `(1,)`     | 初始 0      |
| 根输入   | `Root::u`          | `(1,)`     | 恒定 1      |
| 参数     | `Root.plant::gain` | `(1,)`     | 默认 2      |
| 根输出   | `Root::position`   | `(1,)`     | 更新后的 x  |
| 根输出   | `Root::sample_sum` | `(1,)`     | 更新前的 xd |

完整路径以点表示层级，以 `::` 分隔拥有者和信号。显式 export 输出到根系统，不靠猜局部名是否唯一。更多规则见 [core](../components/core/index.md)。

## 运行唯一教学源

完成[安装](installation.md)，从主仓根目录执行：

```bash
uv run --extra jax python docs/examples/hybrid_recording.py --output results/docs-sample
```

下面引用同一个可执行文件；页面不维护第二份抄写代码。验证入口运行该源文件，逐步验算三后端，并做真实 Recorder → Parquet → Loader 往返。

<<< @/examples/hybrid_recording.py

## 预期结果和数值依据

Euler 递推为 `x_(k+1)=0.9*x_k+0.2`。由不动点 2 得：

$$
x_k=2-0.9^k,\qquad x_{d,k}=k.
$$

执行函数在连续状态更新后计算输出，但仍使用更新前的离散状态。记录第 k 步时：

$$
\mathrm{position}_k=x_k,\qquad \mathrm{sample\_sum}_k=k-1.
$$

| 记录 step | time | x / position | xd  | sample_sum |
| --------- | ---- | ------------ | --- | ---------- |
| 1         | 0.1  | 1.1          | 1   | 0          |
| 2         | 0.2  | 1.19         | 2   | 1          |
| 10        | 1.0  | 1.6513215599 | 10  | 9          |

以绝对容差 `1e-12`、`rtol=0` 校验每步，随后回读四个完整路径和时间列。NumPy、CasADi、CPU JAX x64 都应满足同一分析值；这项验收不涉及 GPU、native 或实际飞机性能。

## 产物如何组织

`--output` 下按后端保存：

```text
numpy/   artifacts/ + recording/hybrid_recording.parquet
casadi/  artifacts/ + recording/hybrid_recording.parquet
jax/     artifacts/ + recording/hybrid_recording.parquet
```

每个 recording 目录还含 `hybrid_recording_metadata.json`。Parquet 是数值结果，metadata 描述模型与记录设置，二者应一起移动。artifact 是编译产物与拓扑入口，不是 Parquet。

用程序打印的 artifact 实际入口，不手工拼接内部地址。Recorder 在每次更新后写入 `time=(step+1)*dt`，没有初始状态行。它接收 NumPy 数组，CasADi/JAX 返回值在记录前显式 `to_numpy`，让计算边界和存储边界清楚可见。

## 用 Graph 和 Plot 检查产物

源码环境先执行 `just build-tools`，再执行 `just setup-jax`，将新工具同步进共享环境；从主仓启动：

```bash
uv run --no-sync fr-graph serve --artifact results/docs-sample/numpy/artifacts --port 8001
uv run --no-sync fr-plot serve --data-dir results/docs-sample/numpy/recording --port 8002
```

访问本机 8001，在 Graph 中检查 Root、plant、输入连接和导出输出；访问 8002，在 Plot 中选 `hybrid_recording.parquet`，查看 x、xd、position、sample_sum 与 time 的曲线。Graph 沿 manifest 找实际系统产物；多系统目录则选择本次程序打印的那个。

sample_sum 比 xd 低 1 是现行契约，不是记录丢了一行。[状态时序](../concepts/state-timing.md)逐步解释。

## 排障与下一步

| 症状 | 先检查什么 |
| --- | --- |
| 找不到 JAX | 是否安装 `--extra jax` |
| 轨迹不一致 | x64 是否在首次使用前配置；dt/integrator 是否改变 |
| KeyError 或路径歧义 | 用 `Root.plant::x` 等完整路径 |
| Loader 找不到文件 | filename 是不带扩展名的 stem；metadata 与 Parquet 同目录 |
| 记录数组类型错误 | 先显式 to_numpy，不直接传 DM/JAX Array |
| 图工具读不到数据 | Graph 读 artifact，Plot 读 Parquet 目录 |

先改变 gain 或 u，再按递推修改预期值。改变状态时序时需同步契约、回归和下游。扩展步骤见[维护导航](../maintain/workspace.md#怎样修改或扩展)。
