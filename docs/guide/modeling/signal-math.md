# 信号数学与形状

在 FlyRuler 中，所有信号表达式都返回 `Signal`（内部类型 `PySignal`）对象：它们在声明期只构建计算图，直到编译运行后才算出具体数值。这页汇总了形状规则、Python 运算符支持情况以及完整的 `fr.math` 算子速查。

独立运行示例：`math_shapes.py`、`math_elementwise.py`、`math_logic.py`、`math_linear_algebra.py`（均位于 `packages/fly_ruler/examples/core/`）。

## 最小可运行：向量反馈与限幅

```python
import fly_ruler_core as fr
from fly_ruler_core import ModelSettings, compiler, runtime, targets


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
model = runtime.bind(compiler.compile(program, target=targets.numpy))
u = model.u.build({"Root::command": [1, 4, -4], "Root::velocity": [1, 2, 0]})
result = model.continuous_fn(0.0, model.x.build(), model.xd.build(), u, model.p.build())
values = model.y.read(result.y, by="path")
print(values["Root::force"])  # [1, 5, -5]
print(values["Root::power"])  # 11
```

## 形状、类型与信号属性

FlyRuler 支持**标量、向量和二维矩阵**三种形状：

- 标量可声明为 `(1,)`、`1` 或 `()`，其内部 `dim` 统一归一化为 `[]`。
- 向量 `(3,)` 的 `dim` 为 `[3]`；矩阵 `(2, 3)` 的 `dim` 为 `[2, 3]`。
- 逐元素运算支持同形状操作数，或标量与向量/矩阵混合计算（如 `(3,) + 标量 → (3,)`）；需要改变轴排布时使用 `fr.math.reshape`。
- 包含符号元素的列表应使用 `fr.math.vector([...])` 或 `fr.math.matrix([[...]])` 构造，大型常量数组请放入 `fr.param` 或 `fr.resource`。

::: details `Signal` 常用属性与调试方法

| 属性或方法 | 说明 |
| --- | --- |
| `name`、`path`、`kind` | 名称、完整路径与信号种类（表达式节点 `path` 为空、`kind` 为 `expr`） |
| `dim`、`dtype` | 静态形状与逻辑类型（`Float` / `Bool`） |
| `unit`、`description` | 声明时附带的单位与说明文本（不自动换算数值） |
| `default_value`、`manifold` | 参数默认值 JSON 文本、流形名（不适用时为 `None`） |
| `T` | 矩阵转置表达式 |
| `to_expr_dict()` | 导出局部 DAG 结构字典，便于检查表达式图 |
| `repr(signal)` | 返回 `Signal(完整路径)` 或 `Signal(<expr 算子>)` |
| `hash(signal)` | 按路径或表达式 ID 哈希，可直接作为 `fr.dynamics({state: rhs})` 的键 |
| ::: |

## Python 运算符支持情况

当 `a`、`b` 中至少有一个为信号时，支持以下 Python 运算符（矩阵字面量在左侧时，请显式使用 `fr.math.matmul(A, a)` 以避免 NumPy 抢先接管运算）：

| 写法 | 对应操作与说明 |
| --- | --- |
| `a + b`、`a - b` | 逐元素加、减（`add`、`sub`） |
| `a * b` | 逐元素乘（`mul` / `fr.math.hadamard`） |
| `a / b` | 逐元素真除法（`truediv`） |
| `a ** b` | 逐元素幂（`pow` / `fr.math.power`）；请使用两参数形式 |
| `-a` | 逐元素取负（`neg`） |
| `a @ b` | 矩阵乘法或向量内积（`fr.math.matmul`） |
| `a > b`、`a < b`、`a >= b`、`a <= b` | 逐元素比较，返回 `Bool` 信号 |
| `a[i]`、`a[start:stop:step]`、`A[i, j]` | 静态整数或切片索引（`getitem`） |
| `src >> dst` | 端口接线，等价于 `fr.connect(src, dst)` |

::: warning 避免使用依赖真值的 Python 控制流

信号在声明期没有数值，因此**不支持** `bool(a)`、`if a`、`and`、`or`、`not`、链式比较 `0 < a < 1`、`==`、`!=` 以及内建 `abs(a)` / `round(a)`。请改用 `fr.math` 算子组合条件：

```python
inside = fr.math.logic_and(a > 0.0, a < 1.0)
selected = fr.math.where(inside, a, 0.0)
```

注意 `where` 会对两个分支都求值，需确保两个分支表达式在输入域内均可安全计算。

:::

## 创建与形状算子

以下算子均通过 `fr.math.<名称>(...)` 调用（形状、轴与切片边界均为声明期常量）：

| 算子 | 用法与结果 |
| --- | --- |
| `scalar(value)` | 数值转标量信号，例如 `scalar(2.0)` |
| `vector(data)` | 一维数值或符号序列转向量，例如 `vector([a[0], a[1]])` |
| `matrix(data)` | 按行组织的二维数值或符号序列转矩阵 |
| `zeros(shape)`、`ones(shape)` | 创建指定形状的全零/全一信号，例如 `zeros((2, 3))` |
| `zeros_like(x)`、`ones_like(x)` | 创建与 `x` 同形状的零/一信号 |
| `eye(n)` | 创建 `n × n` 单位矩阵，`n` 为正整数 |
| `reshape(x, shape)` | 保持元素个数改形状，例如 `(6,) → (2, 3)` |
| `flatten(x)` | 按行优先展平为一维向量 |
| `concatenate(arrays, axis=0)` | 沿已有轴拼接（需元素数匹配） |
| `stack(arrays, axis=0)` | 同形状数组沿新轴堆叠 |
| `split(x, indices_or_sections, axis=0)` | 按等分或边界索引切分为信号元组（支持一维与二维） |
| `squeeze(x, axis=None)` | 删除长度为 1 的轴 |
| `unsqueeze(x, axis)`、`expand_dims(x, axis)` | 在指定位置插入长度为 1 的轴，例如 `(3,) → (3, 1)` |

## 三角、双曲、指数与逐元素函数

除 `atan2`、`power` 等双输入函数外，下表算子逐元素计算并保持输入形状（三角函数统一使用弧度）：

| 算子 | 数学含义或有效域 |
| --- | --- |
| `sin(x)`、`cos(x)`、`tan(x)` | 正弦、余弦、正切 |
| `asin(x)`、`acos(x)`、`atan(x)` | 反三角函数；前两者实数域要求 `x ∈ [-1, 1]` |
| `atan2(x, y)` | 两参数反正切（第一参数为纵坐标，第二参数为横坐标，如 `atan2(1, 0) = π/2`） |
| `sinh(x)`、`cosh(x)`、`tanh(x)` | 双曲函数 |
| `asinh(x)`、`acosh(x)`、`atanh(x)` | 反双曲函数；`acosh` 要求 `x ≥ 1`，`atanh` 要求 `-1 < x < 1` |
| `exp(x)`、`log(x)`、`log10(x)` | 指数与对数；对数要求 `x > 0` |
| `sqrt(x)`、`power(x, y)` | 平方根（`x ≥ 0`）与逐元素幂 |
| `abs(x)`、`sign(x)` | 绝对值与符号函数（`-1/0/1`） |
| `ceil(x)`、`floor(x)` | 向上、向下取整 |
| `round(x)` | 舍入到最近偶数（CasADi 不支持） |
| `radians(x)`、`degrees(x)` | 角度与弧度换算 |
| `max(x, y)`、`min(x, y)` | 两输入逐元素较大/较小值 |
| `clip(x, lower, upper)` | 逐元素硬限幅到 `[lower, upper]` |
| `polyval(coeffs, x)` | 多项式求值（系数按最高次到常数项排列） |

## 光滑近似与正则化

优化与线性化场景常需要可微的光滑函数。以下算子均要求显式传入正的有限数 `epsilon=`（记 $p_\epsilon(z)=(z+\sqrt{z^2+\epsilon^2})/2$）：

| 算子 | 计算公式 |
| --- | --- |
| `smooth_abs(x, epsilon=e)` | $\sqrt{x^2+e^2}$，逐元素 |
| `smooth_norm(x, epsilon=e)` | $\sqrt{\sum_i x_i^2+e^2}$，归约为标量 |
| `smooth_positive(x, epsilon=e)` | $p_e(x)$，近似 `max(x, 0)` |
| `smooth_clip(x, lower, upper, epsilon=e)` | $l+p_e(x-l)-p_e(x-u)$，近似硬限幅 |
| `regularized_divide(numerator, denominator, epsilon=e)` | $nd/(d^2+e^2)$，分母为零时平滑归零 |
| `smooth_sqrt(x, epsilon=e)` | $\sqrt{p_e(x)}$，先光滑正化再开方 |

::: tip 合理选取 `epsilon`

`epsilon` 应与输入量的物理尺度匹配，并注意光滑近似会轻微改变零点值（如 `smooth_abs(0, epsilon=e) = e`）。

:::

## 线性代数

| 算子 | 用法与形状 |
| --- | --- |
| `hadamard(a, b)` | 逐元素乘，等价于 `a * b` |
| `matrix(data, sparse=True)`、`A @ x` | 静态稀疏矩阵及矩阵向量/多右端项乘，详见[大表与稀疏矩阵](/guide/modeling/expressions#大表与稀疏矩阵) |
| `matmul(a, b)` | 等价于 `a @ b`；`(m,n) @ (n,k) → (m,k)`，`(m,n) @ (n,) → (m,)` |
| `transpose(x)` | 矩阵转置，等价于 `x.T`（一维向量需列向量时请用 `reshape(v, (n, 1))`） |
| `dot(a, b)` | 等长向量内积，返回标量 |
| `cross(a, b)` | 两个三维向量叉积 |
| `norm(x, ord=2)` | 向量范数（CasADi 支持 `ord=1`、`ord=2` 与 Frobenius） |
| `det(x)`、`inv(x)`、`solve(a, b)` | 方阵行列式、求逆与线性方程求解 `a @ result = b` |

## 比较、逻辑与归约

| 算子 | 用法与结果 |
| --- | --- |
| `greater_than`、`less_than`、`greater_equal`、`less_equal` | 对应 `>`、`<`、`>=`、`<=`，逐元素返回 `Bool` 信号 |
| `logic_and(x, y)`、`logic_or(x, y)`、`logic_not(x)` | 逐元素布尔逻辑组合 |
| `where(cond, x, y)`、`if_else(cond, if_true, if_false)` | 逐元素条件选择 |
| `sum`、`mean`、`prod`（支持 `axis=None`） | 沿指定轴或全局归约（不保留单例轴，需要时显式 `reshape`） |
| `max_reduce`、`min_reduce`（支持 `axis=None`） | 沿轴或全局极值（CasADi 仅支持 `axis=None`） |
| `argmax`、`argmin`（支持 `axis=None`） | 返回极值索引（CasADi 不支持） |

## 索引、函数式更新与导数

| 算子 | 用法与结果 |
| --- | --- |
| `get_at(x, indices)` | 符号索引取值（固定索引优先用 `x[i]`） |
| `update_at(x, indices, values)`、`add_at(x, indices, values)` | 函数式索引写入/累加并返回新副本（CasADi 不支持） |
| `stop_gradient(x)` | 阻断自动微分反向/前向传播（CasADi 不支持） |
| `ste(forward_value, backward_value)` | 直通估计（前向用前者，导数用后者；CasADi 不支持） |
| `call(definition, *inputs, **attributes)` | 调用已注册的用户自定义算子，详见[接入自定义算子](/guide/modeling/operators) |

## 后端差异与常见报错

NumPy 与 JAX 支持上述全套内建算子；CasADi（以及基于 CasADi 生成的 native/C++/PX4 导出）暂不支持 `round`、`argmax`、`argmin`、`update_at`、`add_at`、`stop_gradient`、`ste` 及带 `axis` 的 `max_reduce`/`min_reduce`。

| 现象 | 排查方向 |
| --- | --- |
| `Signal cannot be used as a Python boolean` | 将 `if`/`and`/`or`/`not` 改写为比较算子、`logic_*` 与 `where` |
| 矩阵输出形状或数值不符 | 区分 `*`（逐元素）与 `@`（矩阵乘），检查 `dim` 与 `reshape` |
| `BackendCapabilityError` | 根据报错中的 `operation` 与 `backend` 更换支持该算子的后端或改写表达式 |
| 运行期出现 `NaN` / `Inf` 或梯度异常 | 检查 `log`/`sqrt`/除法的输入定义域，必要时换用光滑近似算子 |

## 下一步

- [Signal API](/api/core/api/types#signal) 与 [math API](/api/core/api/#math)：完整方法签名
- [表达式、形状与资源](/guide/modeling/expressions)：插值表、资源与稀疏矩阵
- [接入自定义算子](/guide/modeling/operators)：封装外部求解器与自定义导数规则
