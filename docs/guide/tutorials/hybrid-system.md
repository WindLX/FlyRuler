# 混合系统：运行、记录与回读

这个任务用不到二十行声明代码建起一个同时含连续状态和离散状态的模型，把它编译成 NumPy、CasADi、JAX 三个后端上的可执行函数，推进十步并与手推递推逐点比对，最后写出 Parquet 再读回来校验。做完之后你会知道每个数组从哪来、每行记录对应哪个时刻，以及为什么第十步的 `sample_sum` 是 9 而不是 10。

模型取一阶连续状态 `x` 和离散累计量 `xd`：

$$
\dot{x}=-x+g u,\qquad x_{d,k+1}=x_{d,k}+u_k .
$$

取 `g=2`、`u=1`、`x_0=1`、`x_{d,0}=0`，积分器 `euler`、`dt=0.1`，推进十步。这些量都是无量纲的教学量，只把时间按秒计；`position` 只是输出名，不代表真实长度。

## 开始之前

先完成[快速上手](../quickstart.md)，再用这份完整脚本练习离散状态和记录。只装基础 `fly-ruler` 即可选 NumPy；把下方各片段连起来时，还需脚本中的导入和辅助逻辑，完整源码在下方，可复制为本地脚本。

已有源码仓库时，在根目录执行：

```bash
python packages/fly_ruler/examples/mainline/hybrid_system.py --backend numpy --output results/hybrid_recording
```

只有已安装的发行包时，展开下面代码并保存为 `hybrid_system.py`，运行 `python hybrid_system.py --backend numpy --output results/hybrid_recording`。需要跨后端对比时，再安装 `fly-ruler[jax]` 并选择 `--backend all`；源码开发环境的准备方法见[安装](../installation.md)。

<details>
<summary>完整可复制脚本</summary>

<<< @/../packages/fly_ruler/examples/mainline/hybrid_system.py

</details>

## 变量一览

FlyRuler 用**完整路径**定位每个信号。路径用 `.` 连接系统与子块，用 `::` 分隔拥有者与端口名，例如 `Root.plant::x` 表示根系统 `Root` 下名为 `plant` 的块所拥有的状态 `x`，而 `Root::u` 表示根系统自己的输入端口。

| 信号     | 完整路径           | 声明维度 | 本任务取值    |
| -------- | ------------------ | -------- | ------------- |
| 连续状态 | `Root.plant::x`    | `(1,)`   | 初值 1        |
| 离散状态 | `Root.plant::xd`   | `(1,)`   | 初值 0        |
| 根输入   | `Root::u`          | `(1,)`   | 恒为 1        |
| 参数     | `Root.plant::gain` | `(1,)`   | 默认值 2      |
| 根输出   | `Root::position`   | `(1,)`   | 更新后的 `x`  |
| 根输出   | `Root::sample_sum` | `(1,)`   | 更新前的 `xd` |

完整路径是跨模块的公共定位方式。短名只在解析唯一时可用，模型一大就不再可靠，所以示例从头到尾都写完整路径。

## 第一步：声明块

`@fr.block` 修饰的函数在调用时把端口和方程写进构建器，而不是逐步执行数值。状态、输入、参数都是符号信号，`dynamics` 声明导数，`next_step` 声明离散更新，`output` 声明块对外可见的量。

<<< @/../packages/fly_ruler/examples/mainline/hybrid_system.py#plant

`fr.param("gain", default=[2.0])` 省略了 `dim`，维度由默认值推断；参数默认值保存在 Python 侧，只有在构建参数数组时才会被取用。

## 第二步：组装系统

`@fr.system` 函数实例化块、连接端口并把输出导出到根系统。`>>` 是 `fr.connect` 的等价写法，方向是源到目标；`fr.export` 把块输出提升为根输出，之后就能用 `Root::position` 这样的路径读到它。

<<< @/../packages/fly_ruler/examples/mainline/hybrid_system.py#system

## 第三步：编译

编译把声明变成某个目标上的可执行函数。`ModelSettings` 决定积分器与步长，`OperationContext` 决定缓存与输出。先 `compiler.prepare(builder, settings=...)`，再通过 `compiler.compile(program, target=...)` 选择目标，最后用 `runtime.bind` 绑定运行实例。编译目标省略时使用 CasADi，显式指定时用 `targets.numpy`、`targets.casadi`、`targets.jax`。

<<< @/../packages/fly_ruler/examples/mainline/hybrid_system.py#compile

`OperationContext(cache="refresh")` 强制重新生成；日常迭代可以用默认的 `"reuse"`，缓存身份会区分声明内容。Graph 可直接读取编译模型的 `model.program.system_ir`；持久化来源由 `model.artifact` 描述，无缓存模型也能直接查看。参数含义与可选值见[编译与后端](../concepts/compilation.md)。

## 第四步：构造初值与输入

`model.x`、`model.xd`、`model.u`、`model.p` 是变量视图，负责在后端数组布局和具名信号之间转换。`build()` 接收"完整路径 → 值"的映射，没给出的信号使用声明默认值或零；`p.default()` 直接取声明好的参数默认值。

<<< @/../packages/fly_ruler/examples/mainline/hybrid_system.py#state

数组的内部排列由编译结果决定，示例不假设某个下标永远对应某个状态，而是始终经过视图读写。

## 第五步：推进十步

`discrete_fn(t, x, xd, u, p)` 返回新的连续状态、新的离散状态、本步输出和 effects。它不修改传入的数组，也不做记录。

<<< @/../packages/fly_ruler/examples/mainline/hybrid_system.py#step

返回数组属于后端自己的类型：NumPy 给 `ndarray`，CasADi 给 `DM`，JAX 给设备数组。示例统一用 `model.to_numpy(...)` 转成 NumPy，再用 `model.x.read(..., by="path")` 按完整路径取值，这样三个后端可以共用同一段断言。

注意输出用的是**更新后的连续状态**和**更新前的离散状态**：第十次调用返回 `xd=10`，而同一时刻的 `sample_sum` 是 9。这条规则与原因见[混合状态与输出时序](../concepts/state-timing.md)。

## 第六步：记录

`Recorder` 按模型布局解释数组，把每次调用后的状态、输出和输入写进内存；`step` 与 `time` 由你提供，它不替你判断记录的是步前还是步后。

<<< @/../packages/fly_ruler/examples/mainline/hybrid_system.py#record

## 第七步：落盘并回读

`save` 写出 Parquet 和同名的 metadata JSON；`Loader` 可用记录内的 spaces 解析完整路径；这里仍传入当初的 `model`，复用它的变量布局。

<<< @/../packages/fly_ruler/examples/mainline/hybrid_system.py#load

## 运行并核对结果

```bash
python packages/fly_ruler/examples/mainline/hybrid_system.py --backend numpy --output results/hybrid_recording
```

Euler 递推是 `x_{k+1}=0.9 x_k + 0.2`，不动点为 2，于是

$$
x_k=2-0.9^k,\qquad x_{d,k}=k,\qquad \mathrm{position}_k=x_k,\qquad \mathrm{sample\_sum}_k=k-1 .
$$

| 记录 step | time | x / position | xd  | sample_sum |
| --------- | ---- | ------------ | --- | ---------- |
| 1         | 0.1  | 1.1          | 1   | 0          |
| 2         | 0.2  | 1.19         | 2   | 1          |
| 10        | 1.0  | 1.6513215599 | 10  | 9          |

示例对每一步用 `atol=1e-12`、`rtol=0` 校验连续状态、离散状态和两个输出，回读阶段再校验四个完整路径与时间列。为满足这项严格的跨后端回归，示例显式让 JAX 使用 CPU x64，再与 NumPy、CasADi 比较；这是示例的精度选择，不是日常 JAX 运行的要求。JAX 默认使用 float32，FlyRuler 不自动启用 x64；`to_numpy` 即使返回 float64 数组，也不会恢复先前 float32 计算时舍入掉的位。

## 产物结构

`--output` 下按后端分目录；单后端运行只产生对应目录，`--backend all` 才产生下面全部目录：

```text
results/hybrid_recording/
├── numpy/
│   ├── artifacts/                              # 编译产物与拓扑入口
│   └── recording/
│       ├── hybrid_recording.parquet            # 数值结果
│       └── hybrid_recording_metadata.json      # 模型与记录设置
├── casadi/
└── jax/
```

Parquet 只存数值，metadata 说明模型与记录设置，两者要一起移动。artifact 是编译产物，不是记录，路径里的哈希由编译内容决定，请使用程序打印的 `model.artifact.path`，不要手工拼接。

## 用 Graph 与 Plot 查看

两者随 Python 包安装。Graph 打开编译产物：

```bash
fr-graph serve --artifact <脚本打印的产物路径>
```

在 Python 中已有模型时可以调用 `graph.serve(model)`；Plot 则先用 Loader 读取记录，在 Python 中选择曲线，再调用 `plot.serve(view)`，详见 [Plot](../components/plot.md)。源码开发先构建两端网页，运行时无需 Node/Deno。Graph 查看模型拓扑，Plot 比较记录或任意数组曲线，不互相代替数据读取入口。

## 常见错误

| 现象 | 检查什么 |
| --- | --- |
| `Backend 'jax' is not available` | 是否装了 JAX extras：PyPI 路径写 `fly-ruler[jax]`，源码路径加 `--extra jax` |
| 轨迹与严格解析值不一致 | 此示例用 `1e-12` 容差，检查 JAX 是否在首次导入前配置为 CPU 与 x64；同时确认 `dt`、积分器未改 |
| `KeyError` 或路径歧义 | 键是否写成 `Root.plant::x` 这样的完整路径 |
| `Loader` 找不到文件 | `filename` 是不带扩展名的 stem；metadata 与 Parquet 是否同目录 |
| 记录时类型报错 | 传入的数组与模型后端不匹配；CasADi `DM`、JAX 数组本身都可以直接记录 |
| Graph 读不到数据 | Graph 读 artifacts，Plot 读 recording，目录不能互换 |

## 相关页面

- [声明式建模](../concepts/modeling.md)：`@fr.block`、`@fr.system` 与信号语义
- [编译与后端](../concepts/compilation.md)：模型设置、生成选项与操作环境的含义和取值
- [混合状态与输出时序](../concepts/state-timing.md)：解释 `xd=10` 而 `sample_sum=9`
- [记录与回读](../runtime/recording.md)：`Recorder` 与 `Loader` 的完整参数
- [安装](../installation.md)：PyPI、源码工作区与两个图工具三条路径
