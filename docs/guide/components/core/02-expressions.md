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

形状规则集中在三处：`fr.input` / `fr.state` / `fr.param` 声明形状（标量可写 `(1,)`、`1` 或 `()`），表达式运算按逐元素或线性代数规则推导形状，`fr.output` 与 `fr.effects` 在推导不出来时用 `dim` / 形状参数补齐。信号参与运算时形状必须相容，`(2,)` 与 `(1,)` 混算会走广播，`(2,)` 与 `(3,)` 会直接报错。

`fr.math` 提供的是符号算子，不是 NumPy 函数：`fr.math.norm`、`fr.math.sum`、`fr.math.clip` 这些名字在声明期只构造表达式，实际计算发生在编译后的后端里。也正因为如此，声明期不能对表达式做 Python 真值判断，需要分支时用 `fr.math` 里的条件算子表达。

## 资源是怎么进入模型的

资源的数据留在 Python 侧，Rust 只接收编译元数据；到代码生成阶段，生成器从编译后的计划里读出资源 payload，把它固化进生成模块。对使用者来说这意味着两件事：一是插值表在声明期就把数值固定下来，运行期没有外部文件依赖；二是同一个模型重复编译时，资源内容参与缓存键，改了表格就会重新生成产物。

## 查表与自动微分

多维 `linear` 是多线性插值：每个坐标轴都做线性插值，各轴的权重相乘。各轴的一对相邻节点共同围成一个插值胞。因此“线性查表”不意味着所有二阶导数都为零。例如，一张二维表在一个胞内表示 $F(a,\delta)=a\delta$，那么 $F_\delta=a$，继续对 $a$ 求导得到 $F_{\delta a}=1$。同一轴的二阶导数在胞内为零，跨轴混合导数可以非零。

CasADi、JAX 和 PyTorch 都保留这种胞内混合导数。控制器如果使用气动力矩对舵偏的 Jacobian，仍然可以在编译后对控制器输出继续求导，得到控制效能随气动状态的变化；不需要把查表手工拆成舵偏切片。Native 执行从 CasADi 生成的图，NumPy 提供表值求值。

内部节点选择右侧胞，最外侧节点使用相邻端胞，超出表格范围时继续沿端胞外推，而不是裁切输入。在节点上取得的 AD 是所选胞的导数。用有限差分复核时，胞内可用中心差分；在节点上应选择对应胞内的单侧差分，不能把跨越节点的中心差分当成单侧导数或光滑性证明。

编译缓存会随查表生成器的变更更新。已经保存的旧模型保留原来的计算图；要使用更新后的导数实现，请从系统声明重新编译，而不是重新加载旧产物。

### 多维 cubic

`cubic` 在每轴至少四个有限、严格递增的数据节点上构造张量积三次样条，支持非等距网格和多个输出。原网格节点精确插值到浮点误差，域内值、梯度和 Hessian 连续；三阶导数不保证跨样条结点连续。not-a-knot 使首两片及末两片分别属于同一三次多项式。

查询坐标不裁切，表外延续该轴首末多项式片，多轴越界按张量积延拓。这个数值定义不扩大表数据的物理有效域。值及全部导数来自同一系数表示，节点和表值固定；NumPy 提供值，CasADi/SX/MX、JAX、Torch 及生成 C/native 支持相应导数图。

<<< @/../packages/fly_ruler/examples/core/resources_cubic.py#cubic-declaration

<<< @/../packages/fly_ruler/examples/core/resources_cubic.py#cubic-nested-ad

使用 JAX 单精度时，cubic 的张量收缩显式采用 `HIGHEST` dot 精度；仍需按实际网格尺度核对一阶和二阶误差。精度由现有 JAX x64 配置或 TorchTarget dtype 选择，不自动改变全局设置。使用当前 cubic 实现需从声明重新编译；加载没有独立语义版本拒绝，字段/形状不兼容时自然报错，旧保存函数也可能继续执行。

## 大表与稀疏矩阵

如果只有部分矩阵位置需要保存系数，用 `fr.resource.sparse_pattern` 声明静态 CSR 结构，再把动态系数和向量交给 `fr.math.sparse_matvec`。例如下方模式仅保存四项，结构中没有出现的位置恒为零；四项系数本身可以随输入、状态或参数变化。

<<< @/../packages/fly_ruler/examples/core/sparse.py#sparse-declaration

`row_ptr` 长度为行数加一，首项为 0、末项为 `nnz`；`columns` 长度为 `nnz`，每行的列索引须严格递增且不重复。`values` 长度必须是 `nnz`，`x` 长度必须是矩阵列数，输出长度是行数，空行输出零。索引属于资源元数据，大数组随现有 assets 保存，不进入动态状态或运行参数。

系数恰为零与结构零不同：显式保存的位置即使当前值为零，也保留相对于该系数的导数。小系数不做阈值截断。模式固定后，改变动态 `values` 和 `x` 无须重编译；改变索引结构需要重新声明。

`values = coefficients(query)` 直接连接到稀疏乘积即可。若 $y=M(q)x$，则 $dy=M(q)dx+M'(q)x\,dq$；查询由状态计算时，其链式导数也保留。CasADi/JAX/Torch 对系数、向量和查询支持可组合 AD，NumPy 提供同一数值求值。下面沿查询坐标求 JVP，不冻结系数：

<<< @/../packages/fly_ruler/examples/core/sparse.py#sparse-ad

CasADi 用 MX 向量和原生稀疏矩阵组织计算，线性表仍只保存原网格节点。例如 26 节点、$N$ 输出只保存 $26N$ 个表值，不复制成 25 个区间的两端。多维表只读取当前胞角点；数学仍是前述多线性插值。相同资源在不同 RK 阶段使用各阶段坐标重新求值，没有跨阶段查询缓存。

运行完整示例：`uv run python packages/fly_ruler/examples/core/sparse.py --output build/sparse`，得到 `value=[0.5, 6.0]` 与 `query_jvp=[1.0, 2.0]`，并保存可重新加载的模型。表示与导数推导见[后端 lowering](/dev/components/core/09-backend-lowering)。

## 边界与常见坑

| 现象 | 先查什么 |
| --- | --- |
| `Unsupported interpolator method` | `method` 只接受 `"linear"` 与 `"cubic"` |
| `Each interpolator grid must be a 1-D array with at least two points` | 每个网格点数组都要是一维且至少两个点 |
| `Cubic grids require at least four finite, strictly increasing nodes` | cubic 的每轴至少四点，必须有限、严格递增且一维 |
| `Interpolator values leading dimensions must match grid lengths` | `values.shape` 的前几维要与各维网格长度一致 |
| `does not match values output size` | `n_out` 与 `values` 尾部维度推出的输出大小不一致 |
| 形状对不上 | `(1,)` 与 `1` 都会归一化为标量；检查索引、reshape 与广播后的形状是否符合预期 |
| 输出读出来形状不对 | `fr.output` 没写 `dim` 时形状靠推导；推导不出来的表达式要显式声明 |
| 声明期想写 `if` 分支 | 声明期没有数值，改用 `fr.math` 的条件算子 |

## 这一章用到的 API

- [声明接口](/api/core/api/index)：`fr.input`、`fr.state`、`fr.output`、`fr.math`
- [API 参考总览](/api/core/index)：`fr.resource` 与资源相关类型
- [运行期与变量视图](/api/core/runtime/index)：读出结果时怎么按路径取值
- 概念页[声明式建模](/guide/concepts/modeling)：表达式、完整路径与作用域
