# 示例：按任务选择下一步

先从能解释结果的小模型开始，再引入混合状态、标准块与工程导出。每个主题的代码都保存在 `packages/fly_ruler/examples/`，教程直接引用这份源码。

## 一阶响应与参数比较

**入门 · 基础 `fly-ruler` · NumPy**

[快速上手](../guide/quickstart.md)包含完整可复制的 `mainline/first_order.py`。把代码存为本地文件后执行：

```bash
python first_order.py --show
python first_order.py --gain 1 3 --output results
```

5 秒末态分别为 `0.994846`、`1.989692`；改增益为 3 后为 `2.984539`。`--show` 打开曲线，`--output` 写入包含初态的 51 行 CSV。下一步学习[声明与连接](../guide/concepts/modeling.md)。

## 混合系统与记录

**进阶 · 基础 `fly-ruler` · NumPy 或 CasADi**

[混合系统实作](../guide/tutorials/hybrid-system.md)提供完整 `mainline/hybrid_system.py`，加入离散累计量，运行十步并读回 Parquet。在已有仓库的根目录运行：

```bash
python packages/fly_ruler/examples/mainline/hybrid_system.py --backend numpy --output results/hybrid_recording
```

独立复制脚本后，把命令中的路径改为 `hybrid_system.py` 即可。预期末态 `x=1.6513215599`、`xd=10`，但输出 `sample_sum=9`；脚本逐步校验并打印记录与 Graph 产物路径。安装 `fly-ruler[jax]` 后可选 `--backend all` 对比三后端。继续读[输出时序](../guide/concepts/state-timing.md)与[记录回读](../guide/runtime/recording.md)。

## 可视化与标准工作流

**进阶 · 基础 `fly-ruler` · 按主题选择**

下面脚本路径相对于 `packages/fly_ruler/examples/`。在仓库根目录运行 `python packages/fly_ruler/examples/<路径>`；已有安装环境可直接运行，不必为示例重建工作区。网页来自已安装 wheel；源码 editable 安装的网页准备见[源码安装](../guide/installation.md#从源码工作区安装)。

| 任务 | 源码 | 运行选项与预期结果 | 讲解 |
| --- | --- | --- | --- |
| 标准块组成仿真循环 | `std/workflow.py` | `--output results/workflow`；十步轨迹与 Parquet 回读一致 | [std](../guide/components/std.md) |
| 查看模型拓扑 | `std/graph.py` | 默认读回真实 HTTP 拓扑并退出；`--serve` 打开浏览器，`--save DIR` 保留模型 | [Graph](../guide/components/graph.md) |
| 比较数组与 XY 曲线 | `std/plot.py` | 默认检查曲线快照；`--show` 打开多面板与百万点尖峰示例 | [Plot](../guide/components/plot.md) |
| 从记录画线并复用样式 | `std/plot_record.py` | `--output results/plot-record`；两条曲线、51 个点，生成 `appearance.py`；`--show` 查看 | [记录与样式复用](../guide/components/plot.md#运行完整的-record-与配置复用示例) |
| 同步、批量与异步记录 | `std/record.py` | `--output results/records`；同步 5 步、两条 4 步批轨迹和异步 Parquet 均按路径读回 | [记录与回读](../guide/components/std/03-record.md) |
| 编排同步与异步循环 | `std/loops.py` | 默认打印 input → dynamics → record 的执行顺序与统计 | [循环与调度](../guide/components/std/02-loops.md) |

## 建模、数值与交付专题

**专题 · 先掌握完整路径与变量视图**

同样使用 `python packages/fly_ruler/examples/<路径>`。脚本开头说明运行参数和独立的数值依据；带命令行参数的脚本可用 `--help` 查询。基础依赖支持 NumPy 与 CasADi；只有选择 JAX 的脚本需要额外安装 `fly-ruler[jax]`。

| 想解决的问题 | 源码 | 预期结果与讲解 |
| --- | --- | --- |
| 复现错误并修复 | `core/error_contracts.py` | 连接维度错误、两个 Python 稳定码与修复后的 `[2.0]`；[错误参照](../errors/index.md) |
| 声明、配置、连线与元数据 | `core/dsl.py`、`core/authoring.py` | 层级系统可编译，端口形状与公开句柄可检查；[声明模型](../guide/components/core/01-declare.md) |
| 表达式与数组数学 | `core/expressions.py`、`core/math_shapes.py`、`core/math_elementwise.py`、`core/math_logic.py`、`core/math_linear_algebra.py` | 校验形状、有效域、条件表达式和线性求解；[Signal 数学](../guide/components/core/09-signal-math.md) |
| 插值与稀疏矩阵表 | `core/resources.py`、`core/resources_cubic.py`、`core/sparse.py` | 核对表值、导数和归档恢复；稀疏示例输出 `[0.5, 6.0]`；[表达式与资源](../guide/components/core/02-expressions.md) |
| 多目标、缓存与声明预算 | `core/compile.py`、`core/casadi_blocks.py`、`core/compilation_resources.py` | `core/compile.py` 固定运行三后端，需要 JAX；比较目标、验证保存恢复、读取编译诊断；[编译](../guide/components/core/03-compile.md)与[预算](../guide/components/core/10-compilation-resources.md) |
| 数值入口与状态采样 | `core/runtime.py`、`core/flow.py`、`core/discrete_sampling.py` | 比较步初/步末规则、零流恒等与两段推进；[运行模型](../guide/components/core/04-run.md) |
| 标准连续与离散块 | `std/blocks.py`、`std/continuous.py`、`std/discrete.py`、`std/discrete_state_space.py` | 核对状态空间模型、限幅、Delay/Memory 旧状态输出与外部 LPV 调度；[标准块](../guide/components/std/01-blocks.md) |
| 物理、坐标、姿态、单位与大气 | `std/physics.py`、`std/rotation_matrix_6dof.py`、`std/wind.py`、`std/coordinates.py`、`std/rotation.py`、`std/units.py`、`std/atmosphere.py` | 校验静力支撑、坐标往返、姿态有效域、风输入和大气数值；[物理与数学](../guide/components/std/04-physics.md) |
| 线性控制与工作点分析 | `std/linear_system.py`、`std/linear_design.py`、`std/solvers.py` | 可控性、LQR 稳定性、频响、配平与线性化；[线性系统](../guide/components/std/05-linear.md)和[分析](../guide/components/std/06-analysis.md) |
| 模型包装成纯状态环境 | `std/env.py` | 用 `--backend numpy` 运行基础路径；默认 CasADi 路径还编译 native，需要 C++ 工具链；[环境接口](../guide/components/std/08-env.md) |
| 用户算子与扩展后端 | `core/operators.py`、`core/extensions.py` | 校验显式注册、保存加载与扩展接口；JAX 导数示例需要 JAX；[用户算子](../guide/components/core/08-operators.md)和[扩展](../guide/components/core/06-extend.md) |
| 本机编译与工程导出 | `core/native.py`、`core/artifacts.py`、`core/subnormal.py` | native 真构建用 `--native`，C++ 真构建用 `--build-cpp`；PX4 需自己的 checkout，浮点探针的 native 路径需本机工具链；[代码生成与依赖](../guide/components/core/05-codegen.md) |

`core/types_contracts.py` 是静态类型契约，供类型检查使用，没有仿真主程序。仓库内的 `examples/README.md` 提供逐文件索引；正式教学运行方式、依赖和预期数值也保存在各脚本的模块说明中。

## 具体飞行器

掌握基础流程后，再选择模型包：[四旋翼](../guide/components/quad.md)、[GTM](../guide/components/gtm.md)、[F16](../guide/components/f16.md)或[eVTOL](../guide/components/evtol.md)。模型资源和依赖由各自手册说明，基础建模课程不要求安装这些包。
