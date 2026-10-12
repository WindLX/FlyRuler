# 插值基准：linear、C² cubic 与嵌套 AD

基准比较固定表的值求值、系统 Jacobian 与外层 JVP，以及真实 GTM 连续仿真。样条数学、表外延拓与后端构图见[后端 lowering](09-backend-lowering.md)，气动表、构型和单位见[GTM 气动数据](../gtm/02-aero-data.md)。数据是具体硬件和负载的观测，不构成延迟门槛或复杂闭环速度承诺。

## 测量环境与协议

`packages/fly_ruler/scripts/benchmark_cubic.py` 对照相同原表的 linear/cubic、真实 Aero 舵效及规则大表。测量环境为 Linux x86_64、Intel i9-14900K、RTX 5090、Python 3.12.11、CasADi 3.8.1、SciPy 1.18.1、JAX 0.11.2。以下基准采于 2026-10-11，采用 SX 展开与 JAX 高级索引的首版表示；v0.1.2 的 MX map 基线和进一步窗口优化见本节后半部分。标量热调用固定性能核 CPU 8，JAX CPU 使用 CPU 0～15，GPU 主测 FP32 并显式同步。构建/冷编译、大表、批量及 Aero JVP 分组使用独立进程；整机热调用和 Aero 值＋gain 在同一进程串行加载产物复核。预热 10 次，五组各 1000 次取中位数，包含 Python 调用与 GPU 提交/同步开销，计时不含 JSON 写入。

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

## v0.1.2 的 MX map 与解析 JVP 基线

同日、同硬件和同数学样条下，CasADi 保留 MX 函数并显式 map 局部系数读取，JAX 使用连续局部块切片与复用收缩的解析 JVP。以下v0.1.2 实现的测量同样固定 CPU 8、预热 10 次并取五组各 1000 次的中位数，独立进程计时排除记录写入；普通 GTM 步进与 Aero 导数负载分别测量。linear 列保留前面的对照值。

| 负载 | linear µs | SX 展开 cubic µs | MX map cubic µs | cubic 改善倍数 |
| --- | --- | --- | --- | --- |
| 4D 表纯值 C JIT | 2.18 | 7.59 | 7.38 | 1.03 |
| 4D 表值＋gain native | 4.49 | 49.81 | 28.35 | 1.76 |
| 4D 表 gain＋外层 JVP C JIT | 4.94 | 94.74 | 46.54 | 2.04 |
| Aero 值＋舵效 gain native | 23.44 | 450.23 | 166.80 | 2.70 |
| Aero gain＋外层 JVP C JIT | 38.77 | 677.48 | 236.95 | 2.86 |
| GTM native RK4 一步 | 13.18 | 145.68 | 113.34 | 1.29 |
| GTM CasADi RK4 一步 | 58.29 | 594.61 | 565.45 | 1.05 |

该版 GTM 连续 100 步 native/CasADi 分别为 11.33/56.15 ms。native 冷编译为 23.85 s、编译入口缓存加载为 12.02 s、产物约 13.30 MiB；CasADi 冷编译为 15.60 s、缓存加载为 12.20 s、产物约 13.86 MiB。核绑定与独立进程的冷编译条件不同于前面的首次基准，应以热调用及实际连续推进比较运行成本。

| 编译负载 | SX 展开冷编译 s | MX map 冷编译 s | SX 展开额外 JVP 编译 s | MX map 额外 JVP 编译 s | SX 展开子进程峰值 GiB | MX map 子进程峰值 GiB |
| --- | --- | --- | --- | --- | --- | --- |
| 4D 表 native | 11.39 | 8.31 | 15.70 | 12.09 | 0.85 | 0.40 |
| Aero native | 122.80 | 30.18 | 574.38 | 19.29 | 17.73 | 2.31 |

该版大表/Aero native 产物约 6.42/13.51 MiB。收益主要来自避免展开后对离散读取反复生成零方向导数；纯值所需的 $4^D$ 支撑与多项式计算量没有减少。CasADi 的矩阵化收缩探针对解释执行有收益，却使 native 高阶热调用变慢，因此该版保留逐轴显式收缩，没有新增外部 C/C++ 内核。

JAX CPU FP64 对 256 个点运行公开系统的 gain＋外层 JVP，该版 linear 与 cubic 在同一组串行进程重测：

| 表维数 | linear µs | 高级索引＋普通 AD cubic µs | 局部切片＋解析 JVP cubic µs | 该版 cubic/linear |
| --- | --- | --- | --- | --- |
| 3D | 86.93 | 606.00 | 162.78 | 1.87 |
| 4D | 143.23 | 875.32 | 456.60 | 3.19 |

该版 cubic 的首次批调用为 3D/4D 0.234/0.331 s，包含 XLA 编译；CPU 使用 0～15。JAX 的慢因主要在局部索引与 AD 中间张量，解析 JVP 与收缩复用改善了 CPU 成本；GPU 的提交和同步成本占比更大，应独立比较，不能由 CPU 倍数推算 GPU 表现。

该版 GPU FP32 的公开系统批量结果如下，所有调用显式同步；小批量中主机提交开销使 linear/cubic 接近：

| 表维数 | linear µs | 该版 cubic µs | 该版 cubic/linear | cubic 首次批调用 s |
| ------ | --------- | ------------- | ----------------- | ------------------ |
| 3D     | 111.55    | 113.10        | 1.01              | 1.210              |
| 4D     | 140.54    | 144.42        | 1.03              | 1.458              |

该版 GPU allocator 全流程峰值（含完整 Hessian 探针）约为 192 MiB，与首版接近。解析求导改变了浮点归约顺序；以下是该版 GPU FP32 对该版 CPU FP64 在前述三处探针的最大绝对差：

| 阶次    | 3D 域内   | 3D 多轴外推 | 4D 域内   | 4D 多轴外推 |
| ------- | --------- | ----------- | --------- | ----------- |
| 值      | `1.52e-7` | `1.04e-4`   | `1.62e-7` | `2.90e-4`   |
| 梯度    | `5.98e-6` | `2.08e-3`   | `5.04e-6` | `7.00e-3`   |
| Hessian | `2.44e-4` | `3.96e-2`   | `3.66e-4` | `1.59e-1`   |

FP32 外推误差没有因性能优化而下降，4D 多轴外推 Hessian 的最大绝对差反而从首版约 0.113 增至 0.159；数学验收使用 FP64。该版 GPU/CPU FP64 Hessian 探针最大绝对差约为 3D `1.25e-10`、4D `1.54e-10`。这些是具体探针的消去误差，不能当作全域误差上界或由 GPU 热调用成本替代精度判断。

## 单轴窗口与二阶方向递推

CasADi 沿最短轴把四个支撑点预打包为一个窗口，在同一 MX 图中计算基函数及全部阶次的导数。读取调用从 $4^D$ 降到 $4^{D-1}$，四节点轴省去定位；没有更换数学样条或求导合同。下表在同进程、同核交替测量 v0.1.2 冻结产物和窗口表示，预热 10 次、五组各 1000 次；加载、JVP 编译和记录写入均在计时外，全部输出先做一致性对照：

| 负载                       | v0.1.2 cubic µs | 窗口 cubic µs | 改善倍数 |
| -------------------------- | --------------- | ------------- | -------- |
| 4D 表值＋gain native       | 28.08           | 12.65         | 2.22     |
| 4D 表 gain＋外层 JVP C JIT | 47.20           | 22.04         | 2.14     |
| Aero 值＋舵效 gain native  | 167.74          | 78.90         | 2.13     |
| Aero gain＋外层 JVP C JIT  | 237.87          | 128.72        | 1.85     |
| GTM native RK4 一步        | 113.51          | 50.77         | 2.24     |

窗口表示的独立进程纯值大表/Aero C JIT 为 3.95/9.91 µs；GTM 连续 100 步为 5.12 ms。相对原 linear 的 13.18 µs，当前 GTM cubic 热一步仍约为 3.9 倍；两者未在窗口对照中重新成对计时，不能把历史 linear 当作同进程新测量。

窗口只沿一轴展开，派生系数存储倍率为 $4(n_{\min}-3)/n_{\min}<4$，公共 payload 保持紧凑。四节点轴不增加系数数量；轴更长的表以有限常量扩张换取读取减少，避免按所有胞展开 $4^D$ 多项式系数。大表、Aero、GTM native 产物分别约 5.70、18.92、19.02 MiB，Aero/GTM 比 v0.1.2 的 13.51/13.30 MiB 增大。对应冷编译为 6.06/30.83/27.79 s，大表/Aero 额外 JVP 编译为 3.97/8.30 s；编译子进程 RSS 高水位约 0.36/2.34/1.52 GiB。运行收益与产物规模应一起评估。

JAX CPU 在梯度 jet 的解析 JVP 中共享收缩前缀及其方向导数，直接形成 Hessian 方向乘积。以下使用公开 System 的 gain＋外层 JVP，B=256，两版源码从独立进程串行构图，全部返回数组显式同步，FP64 为精度基准：

| 维数与设备  | v0.1.2 µs | 当前 µs | 改善倍数 |
| ----------- | --------- | ------- | -------- |
| 3D CPU FP64 | 190.65    | 138.99  | 1.37     |
| 4D CPU FP64 | 522.06    | 336.39  | 1.55     |
| 4D GPU FP32 | 161.79    | 172.99  | 0.94     |

公开 API 的独立进程计时受系统负载影响，例如 4D CPU 旧版五组为 478～544 µs，新版为 332～341 µs。补充同进程 adapter 对照，3D 为 168.24→129.34 µs、4D 为 606.32→459.07 µs，约改善 1.30/1.32 倍；该探针直接使用资源构图与 JAX AD，不等同于公开 System 的完整负载。FP64 梯度/方向二阶导数对照的最大绝对差分别低于 $9\times10^{-16}$/$7\times10^{-13}$。

显式二阶递推在 GPU 探针中更慢，GPU 保留旧一阶规则及定位表达式；对照其大表批量 StableHLO 与 v0.1.2 相同。GPU 查表算子没有采用新的融合规则，表中的小幅回退与相同编译图的运行波动一起报告；这些 GPU 计时未建立独占条件。对所有输出同步也比只等待第一个梯度输出更明确，不能将这里的绝对时间与前文旧协议的 GPU 数字直接相减。

GTM GPU FP32 在共享显卡负载下比较了逐步主机同步和设备内 `lax.scan`：100 步分别为 794.00/674.34 ms，观测时间比约 1.18，scan 首次编译调用约 13.82 s。两条路径保留每步全部输出与 effects，核对终态及完整输出序列，计时不包含记录写入。GPU 空闲条件没有建立，后续重测观测到其他计算进程同时使用两张显卡、利用率接近满载；绝对时间和上述比值只作为共享负载观测，不能据此推导独占 GPU 性能或与 native 的硬件速度比。减少提交与同步的实现保持每步输出，但性能选型仍需空闲设备复核。

数值融合 C 探针把定位、Horner 基函数、值、梯度和 Hessian 方向乘积放进一个循环，使用同一组系数、查询与方向 `[1,2,3,4]`，两函数均返回一个 27 元素向量，同进程交替测量为现行生成 C 23.56 µs、融合原型 5.30 µs。域内、节点和多轴外推三处探针一致。这说明剩余的读取与导数图开销仍有优化空间，但这个数值函数没有注册 AD，也没有进入公开资源或 Aero；接入需要可递归求导的算子族、SX/MX 与独立 C 生成、现有 artifact/ABI 支持及真实 Aero 对照。该倍率不能直接推算整机收益。

## 共享几何、融合接入门与大批量对照

2026-10-12 的对照在同硬件上进一步分离定位、基函数、读取和收缩。正式 CasADi 路径共享同几何、同坐标引用的准备结果，并对 cubic 的完整函数图消重；单 span 不需要定位。消费函数内部保留索引的 `floor`：仅在外层截断索引导数会把无用读取导数留在函数边界内，Aero 外层 JVP 探针曾从约 129 µs 回退至 416 µs，内部消除后回到约 125 µs。最终整图消重进一步避免重复表调用。

同进程交替恢复上一种四点窗口表示与共享准备表示，全部输出先核对一致：

| 负载                      | 窗口表示 µs | 共享准备＋整图消重 µs | 改善倍数 |
| ------------------------- | ----------- | --------------------- | -------- |
| Aero 值＋舵效 native      | 76.65       | 28.02                 | 2.74     |
| Aero 舵效＋外层 JVP C JIT | 127.53      | 36.15                 | 3.53     |
| GTM native RK4 一步       | 50.56       | 47.85                 | 1.06     |

GTM 连续 100 步为 4.74 ms，native 冷编译约 24.83 s；Aero native 冷编译约 31.83 s。普通前向整机改善较小，导数负载收益更大。原始表、默认 linear 与控制器保持原选择。JAX 共享不可变几何缓冲区：两个二维表的 trace 捕获常量从十份降至六份，避免相同几何反复成为独立输入；它保留查询坐标、jit/vmap 与高阶 AD。

### 四阶段诊断

固定 4D 大表、三输出、CPU 8 的独立阶段热调用如下。每个阶段包含自己的 Python/数组 I/O，不能把四列相加作为一次查询总时间；完整值、值＋梯度和方向二阶核分别另测。HVP 入口直接计算梯度的方向导数，不形成完整 Hessian。

| 阶段     | 值所需 µs | 梯度所需 µs | 梯度 JVP 所需 µs |
| -------- | --------- | ----------- | ---------------- |
| 定位     | 2.11      | 2.11        | 2.11             |
| 基函数   | 2.53      | 2.54        | 2.56             |
| 系数读取 | 2.72      | 2.72        | 2.72             |
| 局部收缩 | 3.56      | 4.15        | 5.71             |

数值联合核的纯值、值＋梯度、HVP 分别为 2.49/3.25/4.85 µs。阶段接口会物化传出的支撑块，而联合核在内部读取与收缩，这也是独立阶段不能直接相加的原因。定位不是唯一瓶颈；函数调用、数组输出、重复求值和 AD 边界都会改变实际成本。

### 融合 C 与真实 Aero

融合原型使用同一紧凑系数、固定维数短循环与连续通道布局，按轴形成值、梯度及 HVP。比较沿公开 System 构建的两种函数，用相同 C JIT 签名交替计时；该列与 native 的五参数模型调用不是同一入口：

| 负载                | 正式符号图 µs | 融合原型 µs | 改善倍数 |
| ------------------- | ------------- | ----------- | -------- |
| 4D 表 值            | 3.91          | 2.46        | 1.59     |
| 4D 表 值＋gain      | 11.77         | 5.80        | 2.03     |
| 4D 表 gain＋JVP     | 21.23         | 18.74       | 1.13     |
| 真实 Aero 值        | 9.41          | 3.58        | 2.63     |
| 真实 Aero 值＋gain  | 22.87         | 9.32        | 2.45     |
| 真实 Aero gain＋JVP | 36.13         | 29.02       | 1.24     |

真实 Aero 的值/gain/JVP 最大绝对差约为 `5.53e-10`/`7.28e-11`/`5.06e-12`。值＋梯度的联合数值入口只读一块支撑；AD 接入试验改用三个窄入口，避免无用梯度输出诱发多余高阶工作。早期联合输出注册在大表 gain＋JVP 上约 106 µs，而窄入口约 19 µs；原型注册开销仍明显高于单个数值 HVP 核，不能由 4～5 µs 数值核直接推算系统速度。

| C JIT 负载 | 符号图构图 s | 原型构图 s | 符号图额外编译 s | 原型额外编译 s | 符号图 C 源 MiB | 原型 C 源 MiB |
| --- | --- | --- | --- | --- | --- | --- |
| 4D gain＋JVP | 0.11 | 0.83 | 3.66 | 0.65 | 1.75 | 3.45 |
| Aero gain＋JVP | 14.73 | 19.56 | 7.80 | 2.96 | 8.45 | 10.67 |

构图列包含原型内部 C 核的提前 JIT；额外编译列是外层模型函数的 C JIT。原型三个入口各含固定系数常量，源体积可能增加；不是把全部多维胞展开。JSON 的 RSS 是两种实现及编译子进程的累计高水位，不作为各自独立峰值比较。

这些数值原型数据保存在 `2026-10-12-four-steps.json`。可交付实现采用不同的持久化边界：标准 CasADi 数学图与 payload 按原有 artifact 保存；C/native 冷构建从同一 plan 降低为模板融合节点，`enable_fd=False`，精确 forward 规则连接梯度及直接 HVP。`CodeGenerator` 内联运算体到生成 C，不保存临时外部函数句柄或 DLL 路径。SX/MX 和后续 AD 使用标准数学图，native、C++/PX4 导出使用融合降低。

### 模板降低的正式 native 成本

C 循环位于 `codegen/casadi/templates/cubic/body.c.jinja2`，入口和稀疏形状位于 `external.c.jinja2`。固定系数与端片外推不变。以下是冻结旧共享/CSE native 与新融合 native 在同进程交替计时的结果，调用包含 Python 模型的五参数封装：

| 负载               | 共享/CSE native µs | 模板融合 native µs | 改善倍数 |
| ------------------ | ------------------ | ------------------ | -------- |
| 真实 Aero 值＋gain | 27.80              | 11.22              | 2.48     |
| GTM RK4 一步       | 47.74              | 13.17              | 3.63     |

同原始表和 cubic 方法的 100 步 RK4 连续仿真耗时为 4.74→1.35 ms，终态最大绝对差为 `1.78e-15`。同一工况另测当前 linear 热一步 12.94 µs、100 步 1.32 ms；这是独立进程观测，cubic/linear 热步约 1.02，且两种数学表示产生不同轨迹。该工况的接近不能推算其他查询分布、舵效 AD 或长闭环的成本。

同签名单参数 C JIT 的表/Aero 对照给出值、梯度和外层 JVP 的成本：

| 负载            | 标准符号图 C JIT µs | 模板融合 C JIT µs |
| --------------- | ------------------- | ----------------- |
| 4D 表 值        | 3.92                | 2.43              |
| 4D 表 值＋gain  | 11.67               | 5.82              |
| 4D 表 gain＋JVP | 21.36               | 18.58             |
| Aero 值         | 9.20                | 3.54              |
| Aero 值＋gain   | 22.70               | 9.10              |
| Aero gain＋JVP  | 35.50               | 28.44             |

CasADi 解释执行及直接从标准符号函数编译的 C JIT 保留原图。`benchmark_cubic.py` 的附加 gain/JVP 计时仍来自标准符号图；融合 gain/JVP 对照来自 `benchmark_cubic_fusion.py`，不能混用这两类记录。

| native 成本 | 共享/CSE Aero | 模板融合 Aero | 共享/CSE GTM | 模板融合 GTM |
| --- | --- | --- | --- | --- |
| 冷编译 s | 31.83 | 41.13 | 24.83 | 34.95 |
| 缓存加载 s | 14.82 | 12.55 | 13.63 | 13.20 |
| 产物 MiB | 18.84 | 14.19 | 19.09 | 11.02 |
| 过程峰值 RSS GiB | 2.32 | 2.39 | 1.51 | 1.55 |

融合降低仍增加冷构图成本：需保留可持久化标准图并构建用于 C 的图。临时 DLL 仅承载构图节点，使用 O0，最终 C/native 由 Release 工具链优化；将临时 DLL 从 O3 改为 O0 的诊断观测中，Aero 冷编译 43.96→41.13 s、GTM 35.82→34.95 s，热路径不变。RSS 是完整基准过程的累计高水位。新原始记录与所有样本保存于 `packages/fly_ruler/benchmarks/interpolation/2026-10-12-template-kernel.json`。

### JAX 大批量与布局

查询均匀覆盖归一化网格，B=4096/16384，公开 gain＋JVP 在 CPU FP64/GPU FP32 上串行构图，五组各 30 次、同步全部输出。它与前面 B256、局部聚集查询的绝对时间不是同一负载。

| 设备 | 维数 | B     | linear ms | cubic ms | cubic/linear |
| ---- | ---- | ----- | --------- | -------- | ------------ |
| CPU  | 3D   | 4096  | 0.552     | 1.371    | 2.48         |
| CPU  | 3D   | 16384 | 5.039     | 10.412   | 2.07         |
| CPU  | 4D   | 4096  | 0.901     | 8.716    | 9.67         |
| CPU  | 4D   | 16384 | 9.098     | 45.132   | 4.96         |
| GPU  | 3D   | 4096  | 1.720     | 2.371    | 1.38         |
| GPU  | 3D   | 16384 | 2.323     | 2.355    | 1.01         |
| GPU  | 4D   | 4096  | 2.330     | 1.752    | 0.75         |
| GPU  | 4D   | 16384 | 2.345     | 2.455    | 1.05         |

按胞排序的布局试验保留全部行，并验证排序后的值和导数。独立进程的一次 GPU 观测曾显示约 2.46→0.23 ms；同进程交替复核后，仅为 2.440→2.364 ms，主机排序约 2.301 ms、恢复顺序约 2.265 ms。CPU 同进程为 47.54→47.10 ms，排序约 2.195 ms、恢复约 0.073 ms。因此不把独立进程的十倍差异作为布局收益，也不默认排序。

GTM GPU FP32 连续 100 步，逐步主机同步/设备内 scan 为 786.33/669.47 ms，首次 scan 调用约 14.28 s。保留每步全部输出与 effects，核对完整序列及终态。GPU 上存在其他计算进程，以上数字均为共享负载观测；没有建立独占条件，不能据此选定 GPU 延迟或把排序/scan 的时间比当作固定收益。

记录保存在 `packages/fly_ruler/benchmarks/interpolation/2026-10-12-four-steps.json`。复现阶段诊断与真实 Aero 用：

```bash
taskset -c 8 uv run --no-sync python packages/fly_ruler/scripts/benchmark_cubic_fusion.py --case table --output build/cubic-complete/fusion-table.json
taskset -c 8 uv run --no-sync python packages/fly_ruler/scripts/benchmark_cubic_fusion.py --case aero --output build/cubic-complete/fusion-aero.json
taskset -c 0-15 uv run --no-sync python packages/fly_ruler/scripts/benchmark_cubic.py --case table --dimension 4 --method cubic --target jax --platform cpu --precision float64 --batch 16384 --iterations 30 --distribution uniform --batch-order cell --output build/cubic-complete/jax-order.json
taskset -c 0 uv run --no-sync python packages/fly_ruler/scripts/benchmark_cubic.py --case gtm --method cubic --target jax --platform gpu --precision float32 --steps 100 --iterations 3 --output build/cubic-complete/gtm-scan.json
```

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

窗口与方向递推的原始记录保存于 `packages/fly_ruler/benchmarks/interpolation/2026-10-11-stencil.json`。同进程 native 对照用 `benchmark_cubic_pair.py`，把两版 `targets/native/<key>` 目录传给 `--before`/`--after`；`--case aero --jvp` 会从各自冻结 CasADi program 另编译外层 JVP。JAX adapter 对照先从 tag 导出资源构图源码，数值融合和设备内仿真分别运行：

```bash
git show v0.1.2:packages/fly_ruler/python/fly_ruler_core/codegen/jax/resources.py > build/cubic-fused/jax-v012.py
taskset -c 0-15 uv run --no-sync python packages/fly_ruler/scripts/benchmark_cubic_jax_pair.py --reference build/cubic-fused/jax-v012.py --dimension 4 --platform cpu --precision float64 --output build/cubic-fused/jax-pair.json
taskset -c 8 uv run --no-sync python packages/fly_ruler/scripts/benchmark_cubic_kernel.py --output build/cubic-fused/raw-probe.json
taskset -c 0 uv run --no-sync python packages/fly_ruler/scripts/benchmark_cubic.py --case gtm --method cubic --target jax --platform gpu --precision float32 --steps 100 --iterations 10 --output build/cubic-fused/gtm-gpu.json
```

公开 JAX 两版对照使用完整 v0.1.2 Python 源码快照和同一原生扩展，以独立进程的 `PYTHONPATH` 选择源码；先核对导入来源，不能只恢复旧生成模块后让它导入当前 helper。设备与精度在资源构图之前配置。
