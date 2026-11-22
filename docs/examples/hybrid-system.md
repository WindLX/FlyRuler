# 混合系统：运行、记录与回读

这个案例用不到 20 行声明代码搭建一个同时包含连续状态 `x` 与离散状态 `xd` 的系统，并将其编译到 NumPy、CasADi 与 JAX 三个后端，推进 10 步后与解析递推逐拍比对，最后保存为 Parquet 并用 `Loader` 读回校验。

$$
\dot{x}=-x+g u,\qquad x_{d,k+1}=x_{d,k}+u_k,\qquad x_0=1,\quad x_{d,0}=0,\quad g=2,\quad u=1,\quad \Delta t=0.1.
$$

## 运行完整脚本

```bash
python packages/fly_ruler/examples/mainline/hybrid_system.py --backend numpy --output results/hybrid_recording
```

需要跨后端对拍时，安装 `fly-ruler[jax]` 后将 `--backend numpy` 替换为 `--backend all`。

::: details 展开完整可复制脚本

<<< @/../packages/fly_ruler/examples/mainline/hybrid_system.py

:::

## 信号与完整路径一览

| 信号     | 完整路径           | 维度   | 本案例取值    |
| -------- | ------------------ | ------ | ------------- |
| 连续状态 | `Root.plant::x`    | `(1,)` | 初值 `1.0`    |
| 离散状态 | `Root.plant::xd`   | `(1,)` | 初值 `0.0`    |
| 根输入   | `Root::u`          | `(1,)` | 恒为 `1.0`    |
| 参数     | `Root.plant::gain` | `(1,)` | 默认值 `2.0`  |
| 根输出   | `Root::position`   | `(1,)` | 步末新 `x`    |
| 根输出   | `Root::sample_sum` | `(1,)` | 提交前旧 `xd` |

## 分步解析

### 1. 声明块与系统

<<< @/../packages/fly_ruler/examples/mainline/hybrid_system.py#plant

<<< @/../packages/fly_ruler/examples/mainline/hybrid_system.py#system

### 2. 编译与构造初态

<<< @/../packages/fly_ruler/examples/mainline/hybrid_system.py#compile

<<< @/../packages/fly_ruler/examples/mainline/hybrid_system.py#state

### 3. 推进十步并跨后端比对

<<< @/../packages/fly_ruler/examples/mainline/hybrid_system.py#step

使用 `model.to_numpy(...)` 将不同后端的返回数组转为宿主 NumPy 后，即可共用同一套路径断言。由于输出在提交新离散状态前求值，第 10 步返回 `xd_next=10` 的同时 `sample_sum` 为 `9`（原理见[混合状态与输出时序](/guide/concepts/state-timing)）。

### 4. 记录落盘与回读校验

<<< @/../packages/fly_ruler/examples/mainline/hybrid_system.py#record

<<< @/../packages/fly_ruler/examples/mainline/hybrid_system.py#load

## 预期数值与产物结构

Euler 递推公式为 $x_{k+1}=0.9x_k+0.2$，解析通项为 $x_k=2-0.9^k$：

| 记录 `step` | `time` | `x` / `position` | `xd` | `sample_sum` |
| ----------- | ------ | ---------------- | ---- | ------------ |
| 1           | 0.1    | 1.1              | 1    | 0            |
| 2           | 0.2    | 1.19             | 2    | 1            |
| 10          | 1.0    | 1.6513215599     | 10   | 9            |

输出目录 `--output` 按后端分子目录存放编译产物与记录文件：

```text
results/hybrid_recording/
├── numpy/
│   ├── artifacts/                         # 编译产物（可用 fr-graph 查看）
│   └── recording/
│       ├── hybrid_recording.parquet       # 数值轨迹（可用 Loader / Plot 读取）
│       └── hybrid_recording_metadata.json # 模型与记录元数据
├── casadi/
└── jax/
```

::: tip 用 Graph 与 Plot 查看结果

- 查看模型拓扑：`fr-graph serve --artifact <脚本打印的产物路径>`（或在 Python 中 `graph.serve(model)`）。
- 绘制记录曲线：用 `Loader` 读回 `recording/` 后传给 `plot.serve(view)`（见[绘制与比较曲线](/guide/observe/plot)）。

:::

## 常见报错排查

| 现象 | 排查方向 |
| --- | --- |
| `Backend 'jax' is not available` | 安装 `fly-ruler[jax]`（或源码环境使用 `--extra jax`） |
| JAX 与解析值存在 `float32` 偏差 | 跨后端 `1e-12` 精度对比需在导入 JAX 前开启 `enable_x64=True` |
| `KeyError` 或路径找不到 | 统一使用 `Root.plant::x` 完整路径 |
| `Loader` 找不到文件 | `filename` 不带扩展名，且 `.parquet` 与 `_metadata.json` 须在同一目录 |

## 相关阅读

- [声明式建模](/guide/concepts/modeling) · [混合状态与输出时序](/guide/concepts/state-timing) · [记录与回读](/guide/runtime/recording)
