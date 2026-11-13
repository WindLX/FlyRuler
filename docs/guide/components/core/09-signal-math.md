# PySignal、运算符与数学算子

写一个限幅反馈律时，可以直接写 `fr.math.clip(2.0 * command - velocity, -5.0, 5.0)`。其中 `command`、`velocity` 和整个结果都是 `PySignal`（公开类型名 `Signal`）：它们描述计算关系，不是当前时刻的数值。这一章先演示从表达式到数值，再列出全部 Python 运算符和 `fr.math` 公开算子。

形状、逐元素、逻辑与线性代数的独立运行示例分别是 `packages/fly_ruler/examples/core/math_shapes.py`、`packages/fly_ruler/examples/core/math_elementwise.py`、`packages/fly_ruler/examples/core/math_logic.py` 和 `packages/fly_ruler/examples/core/math_linear_algebra.py`。

## 最小可运行：向量反馈与限幅

```python
from fly_ruler_core import runtime

from fly_ruler_core import ModelSettings, artifacts, compiler, targets
from fly_ruler_core import api as fr


@fr.block
def Feedback() -> None:
    command = fr.input("command", (3,))
    velocity = fr.input("velocity", (3,))
    force = fr.math.clip(2.0 * command - velocity, -5.0, 5.0)
    fr.output("force", force)
    fr.output("power", fr.math.dot(force, velocity), dim=(1,))


@fr.system
def Root() -> None:
    command = fr.input("command", (3,))
    velocity = fr.input("velocity", (3,))
    feedback = Feedback("feedback")
    command >> feedback.command
    velocity >> feedback.velocity
    fr.export(force=feedback.force, power=feedback.power)


program = compiler.prepare(Root.build("Root"), settings=ModelSettings())
target_program = compiler.compile(program, target=targets.numpy)
model = runtime.bind(target_program)
u = model.u.build({"Root::command": [1, 4, -4], "Root::velocity": [1, 2, 0]})
result = model.continuous_fn(0.0, model.x.build(), model.xd.build(), u, model.p.build())
values = model.y.read(result.y, by="path")
print(values["Root::force"])  # [1, 5, -5]
print(values["Root::power"])  # 11
```

`2.0 * command` 构造乘法节点，`fr.output` 声明输出，`>>` 登记连接；只有最后调用 `continuous_fn` 才计算数值。改变输入 `u` 不必重新声明或编译。

## 形状、类型与信号属性

公开形状支持标量、向量和矩阵。标量可声明为 `(1,)`、`1` 或 `()`，内部标量的 `signal.dim` 为 `[]`；向量 `(3,)` 的 `dim` 为 `[3]`，矩阵 `(2, 3)` 的 `dim` 为 `[2, 3]`。`(1,)` 会归一化为标量，不能把它当成始终保留一维轴的 NumPy 数组。

逐元素计算最常用的搭配是同形状操作数，或标量与向量/矩阵混算。例如 `(3,) + 标量 → (3,)`。不要据此假设支持任意 NumPy 高维广播；矩阵与向量组合时，用 `reshape` 明确轴，用 `@` 表达线性代数。形状不相容可能在声明、编译检查或后端构图/执行时暴露。`dim=` 用来声明输出形状，不能把不相容的运算变成合法运算。

`fr.math` 的操作数通常可以是信号或 Python/NumPy 数值字面量；包含符号元素的数组用 `fr.math.vector([x[0], x[1]])` 或 `fr.math.matrix([[a, b], [c, d]])` 构造。大型固定数据优先放进 `fr.param(default=...)` 或资源，避免写成巨大表达式字面量。

| 属性或方法 | 读到什么 |
| --- | --- |
| `name`、`path`、`kind` | 名称、完整端口路径、信号种类；表达式 `path` 为空，`kind` 为 `expr` |
| `dim`、`dtype` | 静态形状与逻辑类型，如 `Float`、`Bool`；不是后端数组的浮点精度 |
| `unit`、`description` | 声明时附带的单位与说明；单位字符串不自动换算数值 |
| `default_value`、`manifold` | 参数默认值的 JSON 文本、流形名；不适用时为 `None` |
| `T` | 转置表达式，见下方线性代数 |
| `to_expr_dict()` | 导出紧凑 DAG 文档（nodes/root 局部引用）以便检查；不是数值求值入口 |
| `repr(signal)` | 显示 `Signal(完整路径)` 或 `Signal(<expr 算子名>)`，便于声明期调试 |
| `hash(signal)` | 按端口路径或表达式 ID 哈希，可用作 `fr.dynamics({state: rhs})` 的键 |

## Python 运算符：哪些能写，哪些不能写

以下 `a`、`b` 至少有一个是信号。算术支持信号在左侧，也支持 Python 数值常量在左侧，例如 `2.0 - a`、`2.0 / a`、`2.0 ** a`；矩阵字面量在左侧时，显式用 `fr.math.matmul(A, a)` 避免由 NumPy 先接管运算。

| 写法 | 含义与对应算子 |
| --- | --- |
| `a + b`、`a - b` | 逐元素加、减；IR 为 `add`、`sub` |
| `a * b` | 逐元素乘；IR 为 `mul`，也可写 `fr.math.hadamard(a, b)` |
| `a / b` | 逐元素真除法；IR 为 `truediv`，不自动处理零分母 |
| `a ** b` | 逐元素幂；IR 为 `pow`，也可写 `fr.math.power(a, b)`；不要用三参数 `pow(a, b, modulo)`，当前实现忽略 modulo |
| `-a` | 逐元素取负；IR 为 `neg` |
| `a @ b` | 矩阵乘法/向量内积；等价于 `fr.math.matmul(a, b)`，不是逐元素乘法 |
| `a > b`、`a < b`、`a >= b`、`a <= b` | 逐元素比较；返回 `Bool` 信号，分别对应 `greater_than`、`less_than`、`greater_equal`、`less_equal` |
| `a[i]`、`a[start:stop:step]`、`A[i, j]` | 静态整数、切片或两轴索引；IR 为 `getitem` |
| `src >> dst` | 接线，等价于 `fr.connect(src, dst)`，返回 `dst`；不是移位或数学表达式，目标须为合法输入端口 |
| `bool(a)`、`if a` | 抛 `TypeError`；信号没有声明期真值 |

没有实现符号 `==`、`!=`、`&`、`|`、`~`、`//`、`%`、一元 `+`、内建 `abs(a)` 和 `round(a)`。特别是 `a == b` 不能用来构造逐元素相等条件。绝对值和取整分别用 `fr.math.abs`、`fr.math.round`；布尔组合用 `logic_and`、`logic_or`、`logic_not`。

Python 的 `and`、`or`、`not`、链式比较 `0 < a < 1` 和 `x if cond else y` 都会要求真值，不能用于符号条件。应分别写两次比较再组合：

```python
inside = fr.math.logic_and(a > 0.0, a < 1.0)
selected = fr.math.where(inside, a, 0.0)
```

`where`/`if_else` 是逐元素选择，不是 Python 短路控制流。不要用 `where(x > 0, log(x), 0)` 掩盖另一分支的非法定义域；先使两个候选表达式在输入域内都可计算。

## 创建与形状算子

下表所有函数都通过 `fr.math.<名称>(...)` 调用。形状、轴、切片边界、分片数和 `epsilon` 是声明期配置，不是运行期信号。

| 算子 | 用法与结果 |
| --- | --- |
| `scalar(value)` | 数值转标量信号，例如 `scalar(2.0)` |
| `vector(data)` | 一维数值或符号序列转向量，例如 `vector([a[0], a[1]])` |
| `matrix(data)` | 按行组织的二维数值或符号序列转矩阵 |
| `zeros(shape)`、`ones(shape)` | 创建指定形状的全零/全一信号，例如 `zeros((2, 3))` |
| `zeros_like(x)`、`ones_like(x)` | 创建与 `x` 同形状的零/一信号 |
| `eye(n)` | 创建 `n × n` 单位矩阵，`n` 为正整数 |
| `reshape(x, shape)` | 保持元素个数并改形状，例如 `(6,) → (2, 3)`；跨后端使用明确的非负维度 |
| `flatten(x)` | 按行优先顺序展平为一维，例如 `[[1, 2], [3, 4]] → [1, 2, 3, 4]` |
| `concatenate(arrays, axis=0)` | 沿已有轴拼接；常用等长向量拼接，如两个 `(3,) → (6,)`；当前编译检查要求各项元素数相同 |
| `stack(arrays, axis=0)` | 同形状数组沿新轴堆叠，例如两个 `(3,) → (2, 3)`；结果仍须在支持的秩内 |
| `split(x, indices_or_sections, axis=0)` | 返回信号元组；`split(v, 2)` 等分，要求轴长可整除；`split(v, [2, 5])` 按边界切片 |
| `squeeze(x, axis=None)` | 删除长度为 1 的轴；省略轴则删除所有单例轴 |
| `unsqueeze(x, axis)`、`expand_dims(x, axis)` | 在指定位置插入长度为 1 的轴，例如 `(3,) → (3, 1)` |

`split` 接受一维或二维存储，负轴从末尾计数。显式边界中的负数相对轴末端解释，越界值裁剪到轴范围；非单调边界不重排，可能产生空切片。标量不支持 `split`。

## 三角、双曲、指数与逐元素函数

除 `atan2`、`power` 等双输入函数外，下列函数接受一个操作数，逐元素计算并保留形状。三角函数输入为弧度，反三角函数输出为弧度；数学定义域由调用者保证。

| 算子 | 数学含义或有效域 |
| --- | --- |
| `sin(x)`、`cos(x)`、`tan(x)` | 正弦、余弦、正切；`tan` 的极点须避开 |
| `asin(x)`、`acos(x)`、`atan(x)` | 反正弦、反余弦、反正切；前两者实数域要求 `x ∈ [-1, 1]` |
| `atan2(x, y)` | 两参数反正切；注意接口首参名虽为 `x`，仍是标准 `atan2` 的第一参数，即纵坐标，第二参数为横坐标。例如 `atan2(1, 0) = π/2` |
| `sinh(x)`、`cosh(x)`、`tanh(x)` | 双曲正弦、余弦、正切 |
| `asinh(x)`、`acosh(x)`、`atanh(x)` | 反双曲函数；实数域 `acosh` 要求 `x ≥ 1`，`atanh` 要求 `-1 < x < 1` |
| `exp(x)`、`log(x)`、`log10(x)` | 自然指数、自然对数、常用对数；对数要求 `x > 0` |
| `sqrt(x)`、`power(x, y)` | 平方根与逐元素幂；实数平方根要求 `x ≥ 0`，幂的有效域取决于底数和指数 |
| `abs(x)`、`sign(x)` | 绝对值；符号值 `-1/0/1` |
| `ceil(x)`、`floor(x)` | 向上、向下取整，结果仍作为数值信号 |
| `round(x)` | 舍入到最近整数，恰好半整数时取偶数，例如 `round(2.5) = 2`；CasADi 不支持 |
| `radians(x)`、`degrees(x)` | 度转弧度、弧度转度，不读取 `unit` 字符串自动判断 |
| `max(x, y)`、`min(x, y)` | 两输入逐元素较大/较小值，不是全数组归约 |
| `clip(x, lower, upper)` | 逐元素硬限幅到闭区间；上下界应满足 `lower ≤ upper` |
| `polyval(coeffs, x)` | 最高次到常数项排列的多项式，例如 `polyval([2, 3, 4], x) = 2*x**2 + 3*x + 4` |

## 光滑近似与正则化

以下函数都要求显式传入关键字参数 `epsilon=`，且为正的有限数。令 $p_\epsilon(z)=(z+\sqrt{z^2+\epsilon^2})/2$，用 $l,u$ 表示上下界、$n,d$ 表示分子与分母。`epsilon` 应按输入量的尺度选取：减小它会更接近原函数，也会让切换附近的曲率更大。

| 算子 | 实际计算公式 |
| --- | --- |
| `smooth_abs(x, epsilon=e)` | $\sqrt{x^2+e^2}$，逐元素 |
| `smooth_norm(x, epsilon=e)` | $\sqrt{\sum_i x_i^2+e^2}$，归约全部元素为标量 |
| `smooth_positive(x, epsilon=e)` | $p_e(x)$，近似 `max(x, 0)` |
| `smooth_clip(x, lower, upper, epsilon=e)` | $l+p_e(x-l)-p_e(x-u)$，近似硬限幅 |
| `regularized_divide(numerator, denominator, epsilon=e)` | $nd/(d^2+e^2)$；分母为零时结果为零，不是把分母裁成 `e` |
| `smooth_sqrt(x, epsilon=e)` | $\sqrt{p_e(x)}$，先光滑正化再开方 |

这些函数改变了数学模型：例如 `smooth_abs(0, epsilon=e) = e`，不是零。需要硬约束时不能用光滑近似替代约束验收。

## 线性代数：`*` 与 `@` 要分清

| 算子 | 用法与形状 |
| --- | --- |
| `hadamard(a, b)` | 逐元素乘，等价于 `a * b` |
| `matrix(data, sparse=True)`、`A @ x` | 静态矩阵自动提取严格非零结构，矩阵向量、多右端项与转置仍用普通数学表达 |
| `matmul(a, b)` | 等价于 `a @ b`；`(m,n) @ (n,k) → (m,k)`，`(m,n) @ (n,) → (m,)`，`(n,) @ (n,) → 标量` |
| `transpose(x)` | 矩阵行列交换，等价于 `x.T`；一维向量转置不增加轴，需要列向量用 `reshape(v, (n, 1))` |
| `dot(a, b)` | 等长向量内积，返回标量，例如 `[1, 2]·[3, 4] = 11` |
| `cross(a, b)` | 两个三维向量叉积，返回三维向量 |
| `norm(x, ord=2)` | 默认向量欧几里得范数；没有 `axis` 参数。矩阵输入与其他阶数须核对所选后端，不把它当作逐行范数 |
| `det(x)` | 方阵行列式，返回标量 |
| `inv(x)` | 可逆方阵的逆，返回同形状矩阵 |
| `solve(a, b)` | 求解 `a @ result = b`，`a` 为非奇异方阵；比写 `inv(a) @ b` 更直接 |

静态矩阵使用 `fr.math.matrix(data, sparse=True)`，矩阵表使用 `fr.resource.matrix_table(..., sparse=True)`，乘法继续写 `A @ x`，查询和向量保持可微。声明、表查询与 JVP 示例见[大表与稀疏矩阵](02-expressions.md#大表与稀疏矩阵)。

CasADi 的 `norm` 能力检查允许 `ord=1`、`ord=2` 与 Frobenius；公开类型签名为 `ord: float`，常用向量保持默认 `2` 即可。`norm` 和 `dot` 等标量输出可显式写 `fr.output(..., dim=(1,))`。

## 比较、逻辑与归约

| 算子 | 用法与结果 |
| --- | --- |
| `greater_than(x, y)`、`less_than(x, y)` | 等价于 `x > y`、`x < y`，逐元素返回 `Bool` 信号 |
| `greater_equal(x, y)`、`less_equal(x, y)` | 等价于 `x >= y`、`x <= y`，逐元素返回 `Bool` 信号 |
| `logic_and(x, y)`、`logic_or(x, y)`、`logic_not(x)` | 逐元素逻辑与、或、非，操作数应为布尔条件 |
| `where(cond, x, y)` | 条件为真选 `x`，否则选 `y`，逐元素选择 |
| `if_else(cond, if_true, if_false)` | 与 `where` 同类的条件选择接口，不是短路分支 |
| `sum(x, axis=None)`、`mean(x, axis=None)`、`prod(x, axis=None)` | 沿轴求和、均值、乘积；省略轴则归约全部元素 |
| `max_reduce(x, axis=None)`、`min_reduce(x, axis=None)` | 沿轴求最大/最小值；CasADi 仅支持 `axis=None` 全局归约 |
| `argmax(x, axis=None)`、`argmin(x, axis=None)` | 返回极值位置；省略轴按展平输入求索引；CasADi 不支持 |

归约接口没有 `keepdims`。例如 `(2, 3)` 矩阵 `sum(A, axis=0)` 得到 `(3,)`，`sum(A, axis=1)` 得到 `(2,)`，`sum(A)` 得到标量；需要保留行列轴时显式 `reshape`。不要用 Python 的 `max`、`min`、`sum` 代替这些符号接口。

## 索引、函数式更新与导数

| 算子 | 用法与结果 |
| --- | --- |
| `get_at(x, indices)` | gather 取值，适用于符号索引；普通固定分量/区间优先用 `x[i]` 或切片 |
| `update_at(x, indices, values)` | 返回按索引写入后的副本，不原地改变 `x`；CasADi 不支持 |
| `add_at(x, indices, values)` | 返回按索引累加后的副本；重复索引的值累加；CasADi 不支持 |
| `stop_gradient(x)` | 保留数值，阻断经过该节点的自动微分；NumPy 只体现数值，CasADi 不支持 |
| `ste(forward_value, backward_value)` | 原始值取 `forward_value`，导数路径取 `backward_value`；这是显式选择的直通估计，CasADi 不支持 |
| `call(definition, *inputs, **attributes)` | 调用显式注册的用户算子；输入参与求导、静态属性不求导，详见[用户算子与自定义导数](08-operators.md) |

普通 `[]` 接受一到两个静态整数/切片选择器，支持负整数、负步长和切片边界；不接受 `None` 新轴、布尔掩码或信号作为普通下标。添加轴用 `unsqueeze`，符号 gather 用 `get_at`。更新用返回值继续构造表达式，不写 `signal[i] = value`。

`stop_gradient` 和 `ste` 会改变导数传播规则；`abs`、硬限幅、极值、比较与取整则可能不光滑或没有有用梯度。需要线性化时，先按物理含义决定保留硬切换还是使用光滑近似。系统级导数查询使用 `fr.jacobian(output=..., wrt=...)`，它不属于 `fr.math`。

## 后端选择与排障

NumPy、JAX 的能力表收录上述内建算子；JAX 需安装对应可选依赖。CasADi 在生成源码前拒绝 `round`、`argmax`、`argmin`、`update_at`、`add_at`、`stop_gradient`、`ste`，也拒绝带指定轴的 `max_reduce`/`min_reduce`。Native、C++ 与 PX4 出口走 CasADi 生成链，沿用这些限制。用户 `call` 的值、导数与 codegen 能力由注册提供者单独声明。

| 现象 | 改法 |
| --- | --- |
| `Signal cannot be used as a Python boolean` | 去掉 `if`、`and/or/not`、链式比较，改用比较算子、`logic_*` 与 `where` |
| 矩阵输出与预期不同 | 先区分 `*` 的逐元素乘与 `@` 的矩阵乘，再核对 `dim` 和 reshape 的轴 |
| 普通索引拒绝参数 | 固定索引用整数/切片；信号索引用 `get_at`，插轴用 `unsqueeze` |
| `BackendCapabilityError` | 按错误的 `operation`、`backend`、`path` 定位；更换所需后端或改写该算子 |
| 出现 NaN/Inf 或导数异常 | 检查除法、对数、平方根与幂的定义域，以及硬切换点；按模型需要选择正则化 |

## API 与后续阅读

- [Signal API](/api/core/api/types#signal)：属性和每个运算符对应的方法。
- [math API](/api/core/api/index#math)：完整签名、参数与返回类型。
- [表达式、形状与资源](02-expressions.md)：插值查表和资源进入编译模型的方式。
- [用户算子与自定义导数](08-operators.md)：内建算子以外的纯函数、后端实现与持久化契约。
