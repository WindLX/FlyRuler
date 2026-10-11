# 插值基准：linear、C² cubic 与嵌套 AD

基准比较固定表的值求值、系统 Jacobian 与外层 JVP，以及真实 GTM 连续仿真。样条数学、表外延拓与后端构图见[后端 lowering](09-backend-lowering.md)，气动表、构型和单位见[GTM 气动数据](../gtm/02-aero-data.md)。数据是具体硬件和负载的观测，不构成延迟门槛或复杂闭环速度承诺。

## 测量环境与协议

`packages/fly_ruler/scripts/benchmark_cubic.py` 对照相同原表的 linear/cubic、真实 Aero 舵效及规则大表。测量环境为 Linux x86_64、Intel i9-14900K、RTX 5090、Python 3.12.11、CasADi 3.8.1、SciPy 1.18.1、JAX 0.11.2。以下基准采于 2026-10-11，采用 SX 展开与 JAX 高级索引的首版表示；当前 MX map 与 JAX 解析 JVP 的对照见本节后半部分。标量热调用固定性能核 CPU 8，JAX CPU 使用 CPU 0～15，GPU 主测 FP32 并显式同步。构建/冷编译、大表、批量及 Aero JVP 分组使用独立进程；整机热调用和 Aero 值＋gain 在同一进程串行加载产物复核。预热 10 次，五组各 1000 次取中位数，包含 Python 调用与 GPU 提交/同步开销，计时不含 JSON 写入。

## GTM 连续仿真

整机使用 full-scale NORMAL、默认一阶发动机、关闭地面接触、RK4 与 10 ms 步长。初态为 NED 位置 `[0,0,-1000]` m、机体系速度 `[100,0,0]` m/s、单位四元数和 40% 配平油门；恒定输入 `[0,0,0,40]`，默认参数、零噪声与扰动。热调用与实际连续推进 100 步分别计时：

| 后端 | 方法 | 声明构建 s | 冷编译 s | 编译入口缓存命中 s | 热一步 µs | 连续 100 步 ms | 产物 MiB |
| --- | --- | --- | --- | --- | --- | --- | --- |
| CasADi | linear | 0.154 | 17.30 | 12.84 | 58.29 | 5.86 | 61.8 |
| CasADi | cubic | 0.178 | 18.87 | 13.88 | 594.61 | 58.48 | 26.9 |
| native | linear | 0.152 | 26.40 | 12.07 | 13.18 | 1.35 | 61.5 |
| native | cubic | 0.170 | 61.54 | 13.76 | 145.68 | 14.59 | 28.9 |

冷编译与编译入口的缓存命中时间来自未绑定核的独立进程；固定核的热调用重新加载同一产物，保留相同数值图。直接 `Compiler.load` 的时间分别为 CasADi linear/cubic 1.28/1.27 s、native 0.72/0.96 s，它与 `Compiler.compile` 的缓存命中是不同入口。产物大小为 `runtime.artifact.path` 对应 program/native 目录下的文件总和，native 包含构建目录，不包含目录外共享的 system/plan/assets；整个测量进程 RSS 高水位约 1.53～1.56 GiB。紧凑 cubic 存储更小，但这些数据中 native 热一步成本约为 linear 的 11.1 倍。

cubic CasADi/native 的 1 s 终态相同；与 linear 相比，位置分量最大差 5.36 mm、机体系速度分量最大差 0.01137 m/s、四元数分量最大差约 `2.51e-5`。两种方法表示不同函数，无需强制轨迹相同。恒定输入的短段开环计时也不能直接换算复杂闭环的总成本。

## Aero 舵效与嵌套 AD

真实 Aero 查询为速度 `[99,3,8]` m/s、舵面 `[2.31,0.4,0.3]` deg、角速度 `[0.02,0.03,0.04]` rad/s，固定姿态/高度且零风；gain 是力与力矩对三个舵面的 Jacobian，外层 JVP 的六维方向为全一向量：

| 方法 | 值 C JIT µs | 值＋gain native µs | gain＋外层 JVP C JIT µs | native 冷编译 s | 另编译 JVP s | 编译子进程峰值 RSS GiB |
| --- | --- | --- | --- | --- | --- | --- |
| linear | 3.71 | 23.44 | 38.77 | 33.17 | 14.27 | 2.08 |
| cubic | 22.07 | 450.23 | 677.48 | 122.80 | 574.38 | 17.73 |

JVP 独立编译时间没有包含在 native 冷编译列中。RSS 是全流程子进程的高水位，包含 C 编译；cubic 的高水位发生在外层 JVP 编译。Aero 主进程峰值 RSS 为 linear/cubic 2.08/2.31 GiB，native 产物为 61.4/36.9 MiB。高阶图的编译时间和内存比纯查表更突出，融合读取、基函数及导数的内核应以该负载评估收益。

## 规则大表与 JAX 批量

合成大表使用非等距、归一化的 `32×27×4×6` 网格、三个输出，纯值和 gain＋JVP 用生成 C JIT，值＋gain 用完整 native 模型：

| 方法 | 纯值 µs | 值＋gain µs | gain＋外层 JVP µs | 声明构建 ms | native 冷编译 s | 另编译 JVP s | 产物 MiB |
| --- | --- | --- | --- | --- | --- | --- | --- |
| linear | 2.2 | 4.5 | 4.9 | 2.55 | 5.75 | 1.46 | 28.7 |
| cubic | 7.6 | 49.8 | 94.7 | 7.78 | 11.39 | 15.70 | 9.2 |

该表的主进程 RSS 为 linear/cubic 174/158 MiB，编译子进程为 371/867 MiB；编译入口缓存命中为 0.157/1.210 s。三维批量表取前三轴 `32×27×4`，JAX 对 256 个点执行 `jit(vmap(gain＋JVP))`：

| 表维数 | 设备与精度 | linear 批量 ms | cubic 批量 ms | cubic/linear |
| ------ | ---------- | -------------- | ------------- | ------------ |
| 3D     | CPU FP64   | 0.0888         | 0.6060        | 6.82         |
| 4D     | CPU FP64   | 0.1392         | 0.8753        | 6.29         |
| 3D     | GPU FP32   | 0.1193         | 0.1332        | 1.12         |
| 4D     | GPU FP32   | 0.1483         | 0.1650        | 1.11         |

首次 JAX 批调用包含 XLA 编译，3D CPU linear/cubic 为 0.189/0.250 s，4D CPU 为 0.257/0.345 s，3D GPU 为 0.561/1.357 s，4D GPU 为 0.615/2.345 s；它独立于 Python 模型生成时间。GPU allocator 的全流程峰值使用量（含后续完整 Hessian 精度探针）为 3D linear/cubic 80/192 MiB、4D 96/192 MiB，非整张显卡的总占用。GPU 的小倍率含主机提交和同步成本，不能推断单个查询的加速率。

FP64 用作数学验收基准。FP32 与 CPU FP64 在两处域内探针和一处多轴外推探针的最大绝对差如下；这些是探针误差，不是全域误差上界：

| 阶次    | 3D 域内   | 3D 多轴外推 | 4D 域内   | 4D 多轴外推 |
| ------- | --------- | ----------- | --------- | ----------- |
| 值      | `1.52e-7` | `1.04e-4`   | `1.11e-7` | `1.45e-4`   |
| 梯度    | `2.45e-6` | `1.83e-3`   | `1.93e-6` | `4.86e-3`   |
| Hessian | `2.14e-4` | `3.95e-2`   | `1.22e-4` | `1.13e-1`   |

GPU/CPU FP64 的 Hessian 最大绝对差在 3D/4D 探针上约为 `1.19e-10`/`1.53e-10`。密集非等距轴和外推会放大单精度的消去误差；`HIGHEST` 收缩精度不等于 FP64。

## 局部读取与嵌套 AD 优化后的对照

同日、同硬件和同数学样条下，CasADi 保留 MX 函数并显式 map 局部系数读取，JAX 使用连续局部块切片与复用收缩的解析 JVP。以下当前实现的测量同样固定 CPU 8、预热 10 次并取五组各 1000 次的中位数，独立进程计时排除记录写入；普通 GTM 步进与 Aero 导数负载分别测量。linear 列保留前面的对照值。

| 负载 | linear µs | SX 展开 cubic µs | MX map cubic µs | cubic 改善倍数 |
| --- | --- | --- | --- | --- |
| 4D 表纯值 C JIT | 2.18 | 7.59 | 7.38 | 1.03 |
| 4D 表值＋gain native | 4.49 | 49.81 | 28.35 | 1.76 |
| 4D 表 gain＋外层 JVP C JIT | 4.94 | 94.74 | 46.54 | 2.04 |
| Aero 值＋舵效 gain native | 23.44 | 450.23 | 166.80 | 2.70 |
| Aero gain＋外层 JVP C JIT | 38.77 | 677.48 | 236.95 | 2.86 |
| GTM native RK4 一步 | 13.18 | 145.68 | 113.34 | 1.29 |
| GTM CasADi RK4 一步 | 58.29 | 594.61 | 565.45 | 1.05 |

当前 GTM 连续 100 步 native/CasADi 分别为 11.33/56.15 ms。native 冷编译为 23.85 s、编译入口缓存加载为 12.02 s、产物约 13.30 MiB；CasADi 冷编译为 15.60 s、缓存加载为 12.20 s、产物约 13.86 MiB。核绑定与独立进程的冷编译条件不同于前面的首次基准，应以热调用及实际连续推进比较运行成本。

| 编译负载 | SX 展开冷编译 s | MX map 冷编译 s | SX 展开额外 JVP 编译 s | MX map 额外 JVP 编译 s | SX 展开子进程峰值 GiB | MX map 子进程峰值 GiB |
| --- | --- | --- | --- | --- | --- | --- |
| 4D 表 native | 11.39 | 8.31 | 15.70 | 12.09 | 0.85 | 0.40 |
| Aero native | 122.80 | 30.18 | 574.38 | 19.29 | 17.73 | 2.31 |

当前大表/Aero native 产物约 6.42/13.51 MiB。收益主要来自避免展开后对离散读取反复生成零方向导数；纯值所需的 $4^D$ 支撑与多项式计算量没有减少。CasADi 的矩阵化收缩探针对解释执行有收益，却使 native 高阶热调用变慢，因此当前保留逐轴显式收缩，没有新增外部 C/C++ 内核。

JAX CPU FP64 对 256 个点运行公开系统的 gain＋外层 JVP，当前 linear 与 cubic 在同一组串行进程重测：

| 表维数 | linear µs | 高级索引＋普通 AD cubic µs | 局部切片＋解析 JVP cubic µs | 当前 cubic/linear |
| --- | --- | --- | --- | --- |
| 3D | 86.93 | 606.00 | 162.78 | 1.87 |
| 4D | 143.23 | 875.32 | 456.60 | 3.19 |

当前 cubic 的首次批调用为 3D/4D 0.234/0.331 s，包含 XLA 编译；CPU 使用 0～15。JAX 的慢因主要在局部索引与 AD 中间张量，解析 JVP 与收缩复用改善了 CPU 成本；GPU 的提交和同步成本占比更大，应独立比较，不能由 CPU 倍数推算 GPU 表现。

当前 GPU FP32 的公开系统批量结果如下，所有调用显式同步；小批量中主机提交开销使 linear/cubic 接近：

| 表维数 | linear µs | 当前 cubic µs | 当前 cubic/linear | cubic 首次批调用 s |
| ------ | --------- | ------------- | ----------------- | ------------------ |
| 3D     | 111.55    | 113.10        | 1.01              | 1.210              |
| 3D     | 111.55    | 113.10        | 1.01              | 1.210              |

当前 GPU allocator 全流程峰值（含完整 Hessian 探针）约为 192 MiB，与首版接近。解析求导改变了浮点归约顺序；以下是当前 GPU FP32 对当前 CPU FP64 在前述三处探针的最大绝对差：

| 阶次    | 3D 域内   | 3D 多轴外推 | 4D 域内   | 4D 多轴外推 |
| ------- | --------- | ----------- | --------- | ----------- |
| 值      | `1.52e-7` | `1.04e-4`   | `1.62e-7` | `2.90e-4`   |
| 梯度    | `5.98e-6` | `2.08e-3`   | `5.04e-6` | `7.00e-3`   |
| Hessian | `2.44e-4` | `3.96e-2`   | `3.66e-4` | `1.59e-1`   |

FP32 外推误差没有因性能优化而下降，4D 多轴外推 Hessian 的最大绝对差反而从首版约 0.113 增至 0.159；数学验收使用 FP64。当前 GPU/CPU FP64 Hessian 探针最大绝对差约为 3D `1.25e-10`、4D `1.54e-10`。这些是具体探针的消去误差，不能当作全域误差上界或由 GPU 热调用成本替代精度判断。

## 复现与测量数据

从仓库根目录复现，切换 `--method` 并分别指定输出目录：

```bash
taskset -c 8 uv run --no-sync python packages/fly_ruler/scripts/benchmark_cubic.py --case gtm --method cubic --target native --output build/cubic-opt/gtm-cubic.json
taskset -c 8 uv run --no-sync python packages/fly_ruler/scripts/benchmark_cubic.py --case aero --method cubic --target native --output build/cubic-opt/aero-cubic.json
taskset -c 8 uv run --no-sync python packages/fly_ruler/scripts/benchmark_cubic.py --case table --method cubic --target native --output build/cubic-opt/table-cubic.json
taskset -c 0-15 uv run --no-sync python packages/fly_ruler/scripts/benchmark_cubic.py --case table --dimension 3 --method cubic --target jax --platform cpu --precision float64 --output build/cubic-opt/table3-cubic-cpu.json
taskset -c 0 uv run --no-sync python packages/fly_ruler/scripts/benchmark_cubic.py --case table --dimension 4 --method cubic --target jax --platform gpu --precision float32 --output build/cubic-opt/table4-cubic-gpu.json
```

JSON 保留时间样本、查询值/导数、轨迹终态、产物规模及 RSS，JAX 还保留全部精度探针和 GPU allocator 数据。表格对应的测量记录保存于仓库内 `packages/fly_ruler/benchmarks/interpolation/2026-10-11.json`，包括预热后时间样本、缓存/编译数据与精度探针；路径字段已移除。按复现命令得到的编译产物与新 JSON 写入忽略的 `build/cubic-opt/`。正式实现沿用 payload/artifact，不新增运行期缓存机制。
