# 固定步长积分：定义、目录与生成

FlyRuler 在代码生成时选择显式 Runge–Kutta 主公式，并把系数展开到目标产物中。你修改积分模块时，需要分别维护数学定义、名称查询和生成结果；运行实例不持有 Python 积分器对象。用户仅通过 `ModelSettings.integrator` 选择方法，本模块不导出公共 API。

## 三个文件分别负责什么

| 文件 | 职责 |
| --- | --- |
| `integrator/_tableau.py` | 不可变的 `_ButcherTableau`、构造不变量与派生稀疏权重 |
| `integrator/_catalog.py` | 内置方法系数、别名与只读名称索引 |
| `integrator/__init__.py` | 只说明内部职责，不声明 `__all__` 或重导出内部对象 |

生成器从 `_catalog.py` 显式导入内部查询操作，`_catalog.py` 从 `_tableau.py` 导入数学定义；用户不直接导入这两个实现文件。命名与导出规则见 [Python 模块、命名与注释规范](../../python-module-conventions.md)。

`_ButcherTableau` 使用标准库 dataclass，系数与别名使用 tuple。选择依据见 [Python 数据对象规范](../../python-data-models.md)。构造数学对象不产生注册副作用；只有内置目录中的定义才能通过名称选择，自定义构造对象不会改变目录。

每个方法同时声明规范标识 `id`、显示名称 `name` 和 `aliases`。查询忽略大小写，把空格视作下划线；不同定义占用同一查询名称时，目录构造失败，不覆盖先前定义。`_get_tableau` 对未知名称返回 `None`，生成器据此报告错误，并从 `_available_methods()` 取得有效名称。

## Butcher 表表达什么

对于 $s$ 级显式 RK 方法：

$$
k_i=f\!\left(t_n+c_i h,\;x_n+h\sum_{j<i}a_{ij}k_j\right),
\qquad
x_{n+1}=x_n+h\sum_{i=0}^{s-1}b_i k_i.
$$

索引从零开始，$a$ 使用严格下三角的压缩表示：第 $i$ 行有且只有 $i$ 个系数。构造时检查：

- $s>0$，$a$、$b$、$c$ 的长度均为 $s$，所有系数为有限实数，不接受布尔系数。
- 每行长度等于行索引，不能包含对本级或后级的依赖。
- $\sum_{j<i}a_{ij}=c_i$，保证级状态与级时间的一致性。
- $\sum_i b_i=1$，使常值导数能够被正确积分。

两项求和检查使用 `math.fsum`，相对与绝对容差均为 $10^{-12}$。这些结构与一致性条件之外，高阶精度还取决于完整的 RK 阶条件；声明的 `order` 通过有解析解的数值回归检验。

`active_weights` 与 `active_b` 只保留严格非零系数，由 $a$、$b$ 一次计算而来，不另存一套人工维护的权重。`stages` 是表中级数，不等同于优化或跨步复用后的实际 RHS 调用次数。

## 内置方法只有固定步长主公式

| 规范标识 | 显示名称 | 阶数 | 级数 | 额外别名 |
| --- | --- | --- | --- | --- |
| `euler` | Euler | 1 | 1 | `ode1` |
| `midpoint` | Midpoint | 2 | 2 | — |
| `heun` | Heun | 2 | 2 | `ode2` |
| `bogacki-shampine` | Bogacki-Shampine | 3 | 4 | `bogacki_shampine`、`ode3` |
| `rk4` | RK4 | 4 | 4 | `ode4` |
| `dormand-prince_5` | Dormand-Prince 5 | 5 | 7 | `dormand_prince5`、`dopri5`、`ode5` |
| `dormand-prince_8` | Dormand-Prince 8 | 8 | 12 | `dormand_prince8`、`dop853`、`ode8` |

Bogacki–Shampine、Dormand–Prince 5 和 DOP853 在此只使用主公式系数；没有嵌入误差估计、自动步长控制、稠密输出或跨步 FSAL 复用。DOP853 源方法是 8(5,3)，这里采用其八阶主公式；不能把名称理解为已经提供完整的自适应求解器。方法背景参见 [SciPy 积分方法说明](https://docs.scipy.org/doc/scipy/reference/generated/scipy.integrate.ode.html)与 [DOP853 说明](https://docs.scipy.org/doc/scipy/reference/generated/scipy.integrate.DOP853.html)。

## 一次调用如何推进状态

```text
ModelSettings.integrator
  → 内置目录查询
  → _ButcherTableau 与稀疏权重
  → codegen/python/generator.py
  → 生成的 flow / discrete
  → NumPy、JAX、CasADi 及其 native / 工程导出
```

`flow_fn(t,x,xd,u,p,h)` 对调用方给出的时长 $h$ 执行一个 RK 步；不自行划分子步。各级使用 $t+c_i h$，输入 $u$、参数 $p$ 和旧离散状态 $xd$ 在步内保持不变。零时长返回原连续状态，不执行约束投影。SO(3) 状态由生成器的 `rkmk` 或 `projected` 路径处理，Butcher 表本身不携带流形状态或后端对象。

`discrete_fn` 保存步初采样候选，使用旧离散状态调用一次 `flow_fn(...,dt)`，再求步末候选和输出，最后提交离散更新。修改系数不能改变这套混合系统时序。详见[后端与代码生成](04-backends-codegen.md)与[后端 lowering](09-backend-lowering.md)。

积分模块的实现文件与代码生成实现一起进入目标产物的内容身份，系数或查询实现变化会重新生成目标。已生成并保存的目标继续使用其固化的源码或函数图；加载运行时不重新查询方法目录。

## 扩展与验证

新增内置显式方法时，把身份、别名和系数写在同一处，先通过构造不变量检查，再验证生成结果对解析解的误差与收敛行为。名称测试覆盖规范标识、显示名称和所有声明别名，数值测试覆盖时间依赖的 RHS 与不同后端。

在 `packages/fly_ruler/` 运行：

```bash
just test-python-one tests/core/test_integrator.py
just test-python-one tests/core/test_codegen_numpy.py
just _check-python-core
```

迭代式隐式方法需要额外的残差方程、迭代策略与收敛结果，不能把这些状态放进当前不可变表。引入时另行设计求解执行职责；当前模块只表达显式方法，不提供空的隐式基类、求解器注册框架或自适应步长接口。
