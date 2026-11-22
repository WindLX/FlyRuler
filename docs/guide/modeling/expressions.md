# 表达式、形状与资源

声明出来的信号可以直接参与算术运算或交给 `fr.math` 算子；**形状（shape）**决定每个信号的维度，**资源（resource）**则负责把气动插值表、固定矩阵等常量数据带进模型。

对应示例：`packages/fly_ruler/examples/core/expressions.py`。完整的运算符与 `fr.math` 分类速查见[信号数学与形状](/guide/modeling/signal-math)。

## 最小可运行：插值表与信号索引

<<< @/../packages/fly_ruler/examples/core/expressions.py#02-expressions-1

- **声明插值器**：`fr.resource.interpolator(...)` 接收各轴网格点 `grid_points` 与数据数组 `values`（前导维度须与网格长度一致），返回的可调用对象可直接用 `table(command[0], command[1])` 查询。资源名在当前模型内必须唯一。
- **信号索引与标量形状**：`command[0]` 从 `(2,)` 向量中取出第 0 个分量，内部 `dim` 为 `[]`。声明标量输出时可显式写 `dim=(1,)` 以强调接口契约；表达式形状可推导时也可省略 `dim`。

## 常用选项与形状规则

插值器常用配置参数：

| 参数 | 取值 | 说明 |
| --- | --- | --- |
| `method` | `"linear"`（默认）、`"cubic"` | `linear` 为多线性插值；`cubic` 为多维 C² not-a-knot 三次样条 |
| `n_out` | 整数 | 输出维度；省略时从 `values` 的尾部维度自动推断 |

**形状规则**：`fr.input`、`fr.state`、`fr.param` 声明形状（标量可写 `(1,)`、`1` 或 `()`），`(2,)` 与 `(1,)` 混算时走广播，`(2,)` 与 `(3,)` 混算会在编译期报错。`fr.math` 中的算子在声明期只构造符号节点，因此条件分支请使用 `fr.math.where` 等条件算子，而非 Python `if`。

::: details 资源如何进入模型与缓存

插值表数据在 Python 侧准备，代码生成阶段按目标后端生成求值实现。固定表属于模型内容身份的一部分，修改表数据后重新编译即可生效；大型数组会随 `artifacts.save` 自动打包与恢复。C/C++ 目标的数据部署见[保存与导出产物](/guide/delivery/artifacts)。

:::

## 查表与自动微分 {#查表与自动微分}

多维 `linear` 采用**多线性插值**：每个坐标轴分别做线性插值，再将各轴权重相乘。因此“线性查表”在跨轴方向上存在非零的混合二阶导数（例如二维表在一个胞内表示 $F(a,\delta)=a\delta$，则 $F_{\delta a}=1$），CasADi 与 JAX 均会完整保留这一胞内混合导数。

- **边界与节点选择**：内部节点默认选择右侧插值胞，最外侧节点使用相邻端胞；超出网格范围时沿端胞外推。
- **有限差分核对**：在胞内可用中心差分验证导数；在网格节点处应使用对应胞内的单侧差分。

### 多维 cubic {#多维-cubic}

当需要二阶导数连续（例如轨迹优化或高阶控制律）时，可选 `method="cubic"`（要求每轴至少 4 个严格递增的有限节点，构造张量积 not-a-knot 三次样条）：

<<< @/../packages/fly_ruler/examples/core/resources_cubic.py#cubic-declaration

默认 `extrapolation="polynomial"` 会在表外延续端多项式。若希望抑制远场外推增长，可设置 `extrapolation="linear"`，使表外沿边界切线延拓（域内保持 C²，边界处为 C¹）：

<<< @/../packages/fly_ruler/examples/core/resources_cubic.py#cubic-linear-extrapolation

<<< @/../packages/fly_ruler/examples/core/resources_cubic.py#cubic-nested-ad

::: tip JAX 单精度下的 cubic 精度

在 JAX 默认 `float32` 下，cubic 张量收缩显式使用 `HIGHEST` dot 精度；若对一阶/二阶导数精度有严格要求，建议按[选择数值后端](/guide/concepts/compilation)开启 JAX `x64`。

:::

## 大表与稀疏矩阵 {#大表与稀疏矩阵}

对于含大量零元素的固定矩阵或矩阵插值表，可以通过 `sparse=True` 启用紧凑存储与乘法，写法与普通矩阵一致：

```python
A = fr.math.matrix([[2.0, 0.0, 3.0], [0.0, 4.0, 0.0]], sparse=True)
y = A @ x                    # x:(3,) → y:(2,)
Y = fr.math.matmul(A, X)      # X:(3,r) → Y:(2,r)
z = A.T @ w                  # w:(2,) → z:(3,)
```

`fr.resource.matrix_table(name, grid_points, values, *, method="linear", sparse=False)` 与 `interpolator` 共用 `linear`/`cubic` 数学，区别在于查询结果保留 `(m, n)` 矩阵形状；设置 `sparse=True` 后，仅当所有网格节点在某位置均严格为零时才会压缩该位置。

<<< @/../packages/fly_ruler/examples/core/sparse.py#matrix-table

::: warning 多轴查询的传参方式

`interpolator` 与 `matrix_table` 要求每轴传入一个标量坐标，多轴查询应写为 `table(q[0], q[1])`；直接传入向量 `table(q)` 会触发形状错误。批量求值请使用后端 `vmap` 或 `BatchModel`。

:::

矩阵表乘法 $y = A(q)x$ 在 CasADi 与 JAX 中完整保留对向量 $x$ 和查询坐标 $q$ 的链式导数（包括非线性查询 $q=s^2$ 的二阶导数）：

<<< @/../packages/fly_ruler/examples/core/sparse.py#sparse-ad

<<< @/../packages/fly_ruler/examples/core/sparse.py#sparse-internal-query

::: details 进阶：资产打包阈值、稀疏限制与 native 融合

- **资产阈值**：在声明作用域内，超过 1024 个元素的数组默认写入压缩的 `assets.npz`，可通过 `build_options(BuildOptions(...))` 调整阈值。
- **稀疏作用域**：`sparse=True` 仅适用于固定数值矩阵与 `matrix_table`（支持左乘向量、二维多右端项及转置）；运行期可调参数的 `fr.param` 不支持稀疏压缩，`solve` 等运算请使用普通稠密矩阵。
- **native 融合**：C++/native/PX4 导出会对一维 `linear` 的 `table(q) @ x` 自动按行融合计算，避免先生成整张临时矩阵。

:::

## 常见报错排查

| 现象 | 排查方向 |
| --- | --- |
| `Unsupported interpolator method` | `method` 仅支持 `"linear"` 或 `"cubic"` |
| `Linear grids must be finite and strictly increasing` | 网格必须为一维、有限且严格递增（`linear` 每轴至少 2 点，`cubic` 至少 4 点） |
| `coordinate … must be scalar` | 每轴传一个标量，多轴查询写 `table(q[0], q[1])` |
| `Interpolator values leading dimensions must match grid lengths` | 检查 `values.shape` 前几维是否与各轴网格长度一致 |
| `does not match values output size` | 显式指定的 `n_out` 与 `values` 尾部维度不一致 |
| 形状不匹配或推导失败 | `(1,)` 与 `1` 会归一化为标量；检查索引、reshape 与广播，必要时在 `fr.output` 显式写 `dim` |

## 下一步

- [信号数学与形状](/guide/modeling/signal-math)：查阅所有运算符、`fr.math` 算子与后端支持表
- [声明接口 API](/api/core/api/)：`fr.resource.interpolator`、`matrix_table` 等完整签名
- [保存与导出产物](/guide/delivery/artifacts)：了解资源随模型打包与 C/C++ 部署方式
