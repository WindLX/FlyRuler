# 表达式、形状与资源

声明出来的信号可以直接参与算术运算，也可以交给 `fr.math` 里的算子；形状（shape）决定每个信号的维度，资源（resource）用来把查找表这类常量数据带进模型。这一章把这三件事讲清楚。

对应示例：`packages/fly_ruler/examples/core/expressions.py`（对应当前示例目录里的 `core.expressions` 主题）。

完整的运算符、`fr.math` 分类速查及后端限制见 [PySignal、运算符与数学算子](09-signal-math.md)。

## 最小可运行

<<< @/../packages/fly_ruler/examples/core/expressions.py#02-expressions-1

- `fr.resource.interpolator(...)` 声明一张插值表：`grid_points` 是每个维度上的网格点，`values` 的前导维度要和网格长度一致。声明返回的资源对象可以直接当函数调用，`table(command[0], command[1])` 就是在这张表上取值。
- `command[0]`、`command[1]` 是信号索引：从形状为 `(2,)` 的输入里取出第 0 和第 1 个分量，结果是标量，内部 `dim` 为 `[]`；声明标量输出时可写 `(1,)`。
- `fr.output("response", response, dim=(1,))` 的 `dim` 是显式写下的输出形状。表达式形状可推导时可以省略；插值器返回值、`fr.math.norm` 这类标量结果也可以显式写 `(1,)` 以强调输出契约。
- 资源名在当前 SystemIR 范围内必须唯一，重复声明会在声明期直接报错。

## 常用选项

插值器声明本身带两个常用参数：

| 参数 | 取值 | 说明 |
| --- | --- | --- |
| `method` | `"linear"`（默认）、`"cubic"` | linear 为多线性；cubic 为多维 C² not-a-knot 三次样条 |
| `n_out` | 整数 | 输出维度；省略时从 `values` 的尾部维度推断 |

形状规则集中在三处：`fr.input` / `fr.state` / `fr.param` 声明形状（标量可写 `(1,)`、`1` 或 `()`），表达式运算按逐元素或线性代数规则推导形状，`fr.output` 可以声明输出规格，`fr.effect` 的显式 dim/dtype 则只校验表达式推断结果。信号参与运算时形状必须相容，`(2,)` 与 `(1,)` 混算会走广播，`(2,)` 与 `(3,)` 会直接报错。

`fr.math` 提供的是符号算子，不是 NumPy 函数：`fr.math.norm`、`fr.math.sum`、`fr.math.clip` 这些名字在声明期只构造表达式，实际计算发生在编译后的后端里。也正因为如此，声明期不能对表达式做 Python 真值判断，需要分支时用 `fr.math` 里的条件算子表达。

## 资源是怎么进入模型的

资源的数据由 Python 侧准备，Rust 只接收编译元数据；代码生成阶段从计划中读取资源 payload，按后端生成求值实现。固定表不是运行参数，资源内容参与缓存键，改表后需要重新编译。大数组随模型 artifact 保存和恢复，不需要手工管理数组文件；C/C++ 目标的运行数据部署见[代码生成与产物](05-codegen.md)。

## 查表与自动微分

多维 `linear` 是多线性插值：每个坐标轴都做线性插值，各轴的权重相乘。各轴的一对相邻节点共同围成一个插值胞。因此“线性查表”不意味着所有二阶导数都为零。例如，一张二维表在一个胞内表示 $F(a,\delta)=a\delta$，那么 $F_\delta=a$，继续对 $a$ 求导得到 $F_{\delta a}=1$。同一轴的二阶导数在胞内为零，跨轴混合导数可以非零。

CasADi、JAX 都保留这种胞内混合导数。控制器如果使用气动力矩对舵偏的 Jacobian，仍然可以在编译后对控制器输出继续求导，得到控制效能随气动状态的变化；不需要把查表手工拆成舵偏切片。Native 执行从 CasADi 生成的图，NumPy 提供表值求值。

内部节点选择右侧胞，最外侧节点使用相邻端胞，超出表格范围时继续沿端胞外推，而不是裁切输入。在节点上取得的 AD 是所选胞的导数。用有限差分复核时，胞内可用中心差分；在节点上应选择对应胞内的单侧差分，不能把跨越节点的中心差分当成单侧导数或光滑性证明。

编译缓存会随查表生成器的变更更新。已经保存的旧模型保留原来的计算图；要使用更新后的导数实现，请从系统声明重新编译，而不是重新加载旧产物。

### 多维 cubic

`cubic` 在每轴至少四个有限、严格递增的数据节点上构造张量积三次样条，支持非等距网格和多个输出。原网格节点精确插值到浮点误差，域内值、梯度和 Hessian 连续；三阶导数不保证跨样条结点连续。not-a-knot 使首两片及末两片分别属于同一三次多项式。

默认 `extrapolation="polynomial"`，查询坐标不裁切，表外延续该轴首末多项式片，多轴越界按张量积延拓。这个数值定义不扩大表数据的物理有效域。值及全部导数来自同一系数表示，节点和表值固定；NumPy 提供值，CasADi/SX/MX、JAX 及生成 C/native 支持相应导数图。

<<< @/../packages/fly_ruler/examples/core/resources_cubic.py#cubic-declaration

需要抑制三次外推的远场增长时，设置 `extrapolation="linear"`：表内仍使用原 not-a-knot 样条，表外沿各轴边界切线延拓。它保留非零梯度，不是裁切输出；多个轴同时越界时保留张量积混合项。域内仍为 C²，跨数据边界为 C¹，二阶导数可以跳变。该选项仅改变 cubic 的表外行为，不改变 `method="linear"` 的多线性插值。

<<< @/../packages/fly_ruler/examples/core/resources_cubic.py#cubic-linear-extrapolation

例如表内函数为 $x^3$、右端点为 $1.4$，在 $x=2$ 处切线延拓得到 $1.4^3+3(1.4)^2(2-1.4)=6.272$，导数仍为 $5.88$；默认多项式延拓则得到 $8$。

<<< @/../packages/fly_ruler/examples/core/resources_cubic.py#cubic-nested-ad

使用 JAX 单精度时，cubic 的张量收缩显式采用 `HIGHEST` dot 精度；仍需按实际网格尺度核对一阶和二阶误差。精度由现有 JAX x64 配置选择，不自动改变全局设置。使用当前 cubic 实现需从声明重新编译；加载没有独立语义版本拒绝，字段/形状不兼容时自然报错，旧保存函数也可能继续执行。

## 大表与稀疏矩阵

用普通矩阵或节点矩阵表时，优先使用统一矩阵入口：

```python
A = fr.math.matrix([[2., 0., 3.], [0., 4., 0.]], sparse=True)
y = A @ x                    # x:(3,) → y:(2,)
Y = fr.math.matmul(A, X)      # X:(3,r) → Y:(2,r)
z = A.T @ w                  # w:(2,) → z:(3,)
```

在 `@fr.block` / `@fr.system` 构建作用域内，有限实数常量无论是否设置 `sparse=True`，都使用同一资源准备和打包流程；`sparse` 只选择完整或紧凑存储。声明保留当前数值的快照，之后修改原 NumPy 数组不会改变已声明矩阵。符号矩阵和普通 Bool 矩阵仍保留原表达式及类型。作用域外的 `fr.math.matrix(data)` 仍可构造和复用表达式常量，数值数组同样参与载荷托管；固定矩阵的 `sparse=True` 声明要求构建作用域。

结构稀疏仅用于固定数据可确定的矩阵结构：

| 声明 | `sparse` 的作用 |
| --- | --- |
| `fr.math.matrix(固定有限实数数组, sparse=True)` | 提取严格非零位置，使用紧凑存储 |
| `fr.resource.matrix_table(..., sparse=True)` | 保留任一节点非零的位置；查询时系数可变，结构固定 |
| `fr.math.matrix(含 PySignal 的符号序列, sparse=True)` | 仍构造普通符号表达式，不启用结构稀疏存储；符号矩阵应省略此标记 |
| 矩阵形状的 `fr.param`、`fr.state`、`fr.dstate` | 不提供 `sparse` 声明参数，返回的 `PySignal` 也没有公开的稀疏结构设置接口 |

`param/state/dstate` 的 `default` 只给出默认数值或初值，不定义结构零；默认值中的零在后续赋值中可以变成非零。默认值的载荷托管与矩阵的结构稀疏是独立机制，托管大数组不会把可变矩阵转换为稀疏矩阵。

`fr.resource.matrix_table(name, grid_points, values, *, method="linear", sparse=False)` 与原插值器使用同一套 `linear/cubic` 数学。区别是 `values` 必须为 `(*grid_shape,m,n)`，查询后保留 `(m,n)` 矩阵形状，包括一行、一列和 `1×1`；原 `interpolator` 仍将尾部输出轴展平。`sparse=True` 只删除全部网格节点都严格为零的位置，既不按阈值删小值，也不因当前系数过零删除其导数。

矩阵表与普通插值表都要求每轴一个标量坐标。把含多个元素的输入向量整体交给 `table(q)` 不表示批量查询，会在声明时报告坐标形状错误；多轴查询写 `table(q[0], q[1])`，批量运行使用后端的 `vmap` 或批量模型。

<<< @/../packages/fly_ruler/examples/core/sparse.py#matrix-table

矩阵资源接受有限实数，按后端的浮点精度执行；Bool 矩阵沿用普通稠密声明。静态矩阵与矩阵表在声明时提取结构，内部只插值和计算紧凑系数；直接输出矩阵时返回普通后端数组。符号矩阵或运行参数不能按默认值判零，缺乏静态证明时保留原完整矩阵表达。稀疏矩阵当前支持左乘稠密向量/二维多右端项及转置；`solve` 等未支持的稀疏操作在编译时给出能力错误，不自动展开巨型稠密图。需要其他运算时，使用普通稠密声明；此接口不提供通用稀疏求解器。

数值声明使用统一资产入口：vector、矩阵、隐式数值操作数、默认值和资源数组都先登记身份。默认超过 1024 个元素的数组随 artifact 写入压缩的 `assets.npz`，小数组引用携带内联数值；可用 `build_options(BuildOptions(...))`（从 `fly_ruler_core.api` 导入） 调整阈值。此策略作用于声明作用域；作用域外 Signal 的常量内联在表达式中，以便跨声明复用。稀疏矩阵先压缩再按物理数组判断大小。归档打包与 C/C++ 的运行数据部署是两个层次，后者见[代码生成与产物](05-codegen.md)。

静态数据中全部节点恒零的位置才是结构零；保留下来的系数即使在当前查询处等于零，也保留其导数。小系数不做阈值截断。运行参数继续使用普通矩阵表达，更新参数不依赖稀疏结构扫描。

若 $y=A(q)x$，则 $dy=A(q)dx+A'(q)x\,dq$；查询由状态计算时，其链式导数也保留。CasADi/JAX 对向量和查询支持可组合 AD，NumPy 提供同一数值求值。下面沿查询坐标求 JVP，不冻结系数：

<<< @/../packages/fly_ruler/examples/core/sparse.py#sparse-ad

native/C++/PX4 派生图会对局部的一维 `linear` 矩阵表向量乘法自动融合：用户仍写 `table(q) @ x`，实现按行计算相邻节点的乘积再加权，不先生成整张插值矩阵。稠密表和固定稀疏表共用这一语义，查询与右端项的导数继续保留。当前融合不跨物理端口，不扩展到转置、多右端项、ND 或 cubic；这些表达式仍按原路径正确计算。同一查询矩阵被直接输出或被多个乘法共享时，保留共享矩阵计算，不盲目重复读取节点表。不同累加顺序可能产生浮点舍入差异。实现与三方案成本对照见[后端 lowering](/dev/components/core/09-backend-lowering)。

CasADi 用 MX 向量和原生稀疏矩阵组织计算，线性表仍只保存原网格节点。例如 26 节点、$N$ 输出只保存 $26N$ 个表值，不复制成 25 个区间的两端。多维表只读取当前胞角点；数学仍是前述多线性插值。相同资源在不同 RK 阶段使用各阶段坐标重新求值，没有跨阶段查询缓存。

一维 `linear` 直接求原节点多输出表，不先调用一次插值定位、再读取两个整数节点并重新加权。CasADi 符号路径需要的矩阵通道排列在资源初始化时作用于静态表；运行时直接消费该排列的系数，不在每次查询后重排整条向量。普通插值表的输出顺序、矩阵逻辑行列和其他后端的布局不变；没有新的布局或快路径开关。

一维表对查询坐标分段线性，并不意味着对状态也只有一阶导数。若查询为 $q=s^2$、乘积向量固定，则胞内 $d^2y/ds^2=2M'(q)x$。下面在编译后的符号入口组合 $q=s^2$，再对 $s$ 求二阶导数；在模型声明中直接写非线性查询，也保留同一链式项：

<<< @/../packages/fly_ruler/examples/core/sparse.py#sparse-internal-query

运行完整示例：`uv run python packages/fly_ruler/examples/core/sparse.py --output build/sparse`，得到 `value=[0.5, 6.0]`、`query_jvp=[1.0, 2.0]` 和 `scheduled_hessian=[2.0, 4.0]`，并保存可重新加载的模型。表示、静态准备与导数推导见[后端 lowering](/dev/components/core/09-backend-lowering)。

## 边界与常见坑

| 现象 | 先查什么 |
| --- | --- |
| `Unsupported interpolator method` | `method` 只接受 `"linear"` 与 `"cubic"` |
| `Each interpolator grid must be a 1-D array with at least two points` | 每个网格点数组都要是一维且至少两个点 |
| `Linear grids must be finite and strictly increasing` | linear 网格不能有重复节点、降序节点或非有限值 |
| `Cubic grids require at least four finite, strictly increasing nodes` | cubic 的每轴至少四点，必须有限、严格递增且一维 |
| `coordinate … must be scalar` | 每轴传一个标量，多轴查询写 `table(q[0], q[1])` |
| `Interpolator values leading dimensions must match grid lengths` | `values.shape` 的前几维要与各维网格长度一致 |
| `does not match values output size` | `n_out` 与 `values` 尾部维度推出的输出大小不一致 |
| 形状对不上 | `(1,)` 与 `1` 都会归一化为标量；检查索引、reshape 与广播后的形状是否符合预期 |
| 输出读出来形状不对 | `fr.output` 没写 `dim` 时形状靠推导；推导不出来的表达式要显式声明 |
| 声明期想写 `if` 分支 | 声明期没有数值，改用 `fr.math` 的条件算子 |

## 这一章用到的 API

- [声明接口](/api/core/api/index)：`fr.input`、`fr.state`、`fr.output`、`fr.math`
- [资源与数学接口](/api/core/api/index)：`matrix_table`、`matrix`、`matmul` 与 `transpose`
- [运行期与变量视图](/api/core/runtime/index)：读出结果时怎么按路径取值
- 概念页[声明式建模](/guide/concepts/modeling)：表达式、完整路径与作用域
