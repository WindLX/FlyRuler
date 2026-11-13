# 声明模型

core 的模型由一次声明过程产生：你在 `@fr.block` 与 `@fr.system` 装饰的函数体里描述信号与关系，函数返回时声明结束，得到一个还没做任何数值计算的模型定义。声明期只回答「有哪些量、谁等于谁」，具体数值由编译后的后端计算。

这一章对应示例 `packages/fly_ruler/examples/core/dsl.py`（建模期接口全覆盖）和主线示例 `packages/fly_ruler/examples/mainline/hybrid_system.py`，对应当前示例目录里的 `core.dsl` 主题。

## 声明一个块

<<< @/../packages/fly_ruler/examples/core/dsl.py#01-declare-1

逐行看这段声明：

- `fr.input("command", (2,))` 与 `fr.state("position", (2,))` 声明端口和连续状态，形状用元组给出；一维量也可以简写成整数（`1` 等价于 `(1,)`），但形状复杂时统一用元组更清楚。
- `response = position + 2.0 * command` 是符号表达式，声明期不做数值计算，也不会立刻得到数组。
- `fr.dynamics({position: command})` 给出连续状态的导数，键是状态信号，值是导数表达式。
- `fr.constrain({position: fr.math.clip(position, -1.0, 1.0)})` 声明状态约束，每一步推进后按声明投影一次。
- `fr.effect("command_norm", fr.math.norm(command))` 声明派生量：它随一次调用算出来，但不参与状态推进，也不进入状态向量。
- `fr.output("response", response)` 把表达式暴露成块的输出端口。

块函数体构造声明，不对Signal求值：`if x > 0` 或 `np.asarray(x)` 不能读取信号当前的数值。配置条件、shape和纯数值常量可以在Python中计算，网格、表值与默认数组也可用NumPy准备，再交给声明函数。运行期判断使用 `fr.math` 条件算子；仿真记录、通信与状态更新放在调用者一侧。

诊断量可以附带单位和说明，也可以断言推断出的形状与逻辑类型：

```python
fr.effect("energy", 0.5 * mass * speed**2, unit="J", description="动能")
fr.effect("over_limit", speed > limit, dtype="Bool", description="超速标志")
```

`fr.effect` 返回 None，不创建可接线端口。形状和类型仍由表达式决定，dim/dtype 不执行 reshape、广播或类型转换。`model.effects.info(path)` 可以读取完整路径、dim、dtype、unit 和 description；Bool 是逻辑类型，混合诊断向量的存储仍遵循目标的浮点 ABI。

## 组装系统

系统函数把块连起来，并决定哪些量对外可见：

<<< @/../packages/fly_ruler/examples/core/dsl.py#01-declare-2

<<< @/../packages/fly_ruler/examples/core/dsl.py#01-declare-3

- `command >> gain.command` 表示连接（等价写法是 `fr.connect(command, gain.command)`）；右值是块的输入端口，左值是信号。
- `GainBlock("gain")` 是实例化：块定义可以实例化多次，字符串是实例名，会进入完整路径。
- 嵌套系统照常实例化：`InnerSystem("inner")` 之后像普通块一样连接和取输出。
- `fr.export(response=gain.response)` 把子层的量提升成根导出量。根输入和根导出量的路径没有实例前缀（`Root::command`、`Root::response`），块内部的量带实例前缀（`Root.gain::position`、`Root.inner.gain::position`）。

完整路径是后面所有读写、断言和记录的公共语言：`model.x.keys` 能列出实际路径，`model.x.read(flat, by="path")` 把平坦向量拆回按路径索引的字典。

## 约束、effects 与线性化

三类量都声明在块里，但走的是不同通道：

| 声明 | 进入哪条通道 | 读出的方式 |
| --- | --- | --- |
| `fr.dynamics` / `fr.next_step` | 状态推进 | `discrete_fn` 返回的新状态 |
| `fr.constrain` | 每步投影 | 不单独返回，体现在推进结果里 |
| `fr.effect` | 一次调用的派生量 | `model.effects.read(result.effects, by="path")` |
| 普通 `fr.output` | 输出 | `model.y.read(result.y, by="path")` |

`fr.jacobian` 声明的是一段符号 Jacobian，它同样通过导出量对外可见：

```python
effectiveness = fr.jacobian(output=inner.response, wrt=command, name="effectiveness")
fr.export(response=inner.response, effectiveness=effectiveness)
```

CasADi、JAX 可以计算这段 Jacobian。NumPy 没有系统级自动微分能力；活跃的 Jacobian 查询会在编译时报能力错误，不能通过编译后跳过打印来使用它。

### 选择求导变量

`wrt` 指定输出计算链上的一个物理信号。求导时把它视为独立变量，保持其他独立量不变；它可以是块输入、子系统输入、状态或参数，也可以是输出实际使用的块输出或这个输出的直接导出。

例如，GTM 的气动力矩使用三维舵面位置 `surface_position`。另一路 `actuator_position` 把舵面和有效油门拼成四维观测量，供记录与传感器使用。两路包含相同的舵面数值，但气动力矩没有读取这条四维观测支路。因此控制效能应写成 `fr.jacobian(output=plant.moment_aero, wrt=plant.surface_position)`，不能改用旁路观测量，也不能在调用处传入 `plant.actuator_position[:3]`。

切片和算术结果是临时表达式，没有可供查询的物理路径。把同一个临时表达式分别用于连接和导出，也不会把两处计算合并为一个求导节点。如果需要对这种中间量求导，可以把计算放进块中，用一次 `fr.output` 声明物理输出，再用这个输出端口连接下游并直接导出；也可以在可见作用域中直接选择下游块的输入端口。数值相等不等于处在同一依赖节点上。

编译器在找不到这条依赖关系时会报 `jacobian_no_dependency`，不会默默生成零矩阵。这个查询分析的是当前输出关系；对状态相关输出求输入导数，不会自动把连续动力学积分进来。需要状态转移导数时，对编译后的流或一步映射求导。

### 对控制效能继续求导

若 `effectiveness` 来自载荷对舵偏的 Jacobian，对它求关于气动状态的导数，就会用到载荷的混合二阶导数。编译模型保留这条依赖，包括多线性查表的胞内混合导数。CasADi 可以在模型外继续构图：

```python
feedback = ca.MX.sym("feedback", model.n_u)
result = model.mx.continuous_fn(
    0.0, model.mx.x.build(), model.mx.xd.build(), feedback, model.mx.p.build()
)
effectiveness = model.mx.y.read(result.y, by="path")["Root::effectiveness"]
effectiveness_jacobian = ca.jacobian(ca.vec(effectiveness), feedback)
```

这里的 `ca` 是 `import casadi as ca`。把矩阵 `effectiveness` 用 `ca.vec` 展平后，Jacobian 的每列对应一个反馈分量。`model.mx` 与 SX 视图使用同一模型函数，切换视图不会改变查表或求导语义。查表节点处的分支选择见[查表与自动微分](02-expressions.md#查表与自动微分)。

## 维度与声明值

`dim` 以及 `fr.math.zeros`、`ones`、`reshape` 的形状参数使用非负 Python 整数或其 list/tuple，最多两维。`2.5`、`"3"`、`True` 和含这些元素的维度序列都会报 `TypeError`，不会截断、解析或当作整数使用。

输出、方程右侧和导出值接受 Signal 或数值常量；状态与参数默认值只接受常量。数值常量包括实数、布尔标量、规则 Python 序列和支持 NumPy 数组转换的数值数组，保留矩阵单例轴，不接受字符串、复数、对象数组或不规则序列。未知对象不会默认当成标量；含 Signal 的列表请显式使用 `fr.math.vector` 或 `fr.math.matrix`。

`System.build()` 返回 `ModelDeclaration`：封口的 Rust IR 与独立源资产。把该对象直接交给 `compiler.prepare()`；后续修改声明时传入的 NumPy 数组不会改变已构造模型。

输入类型见 [NumericValue、ExpressionValue 与 ArrayValue](/api/core/api/types#numericvalue)。构建中的类型错误会释放作用域，修正输入后重新调用 `System.build()`。

## 边界与常见坑

| 现象 | 先查什么 |
| --- | --- |
| 编译期报 `Signal path '…' is declared more than once` | 同一个块里名字撞了——例如输出名和状态信号同名，换一个输出名 |
| 声明期报错说状态不能声明在这里 | `fr.state`、`fr.param` 只能出现在块里；系统函数里用 `fr.input` 接根输入、用实例端口做连接 |
| 分不清 `fr.input` 的含义 | 作用域决定语义：块里是组件端口，系统里是根输入 |
| 编译期给出诊断清单 | 清单里通常是未连接的输入端口、重复实例名、缺少 `fr.dynamics` 或 `fr.next_step` |
| 根上读不到输出 | 块里的 `fr.output` 不会自动出现在根上，系统里要 `fr.export` 提升 |
| 约束看起来没生效 | `fr.constrain` 是每步投影，不是把不等式交给积分器；步长与积分方法会影响越界幅度 |
| 路径字符串写错 | 用 `model.x.keys` 或 `model.x.infos` 打印真实路径，再对照前缀规则 |

## 这一章用到的 API

- [声明接口](/api/core/api/index)：`fr.block`、`fr.system`、`fr.input`、`fr.state`、`fr.dynamics`、`fr.constrain`、`fr.effect`、`fr.output`、`fr.export`、`fr.jacobian`
- [编译器与编译计划](/api/core/compiler/index)：`compiler.prepare`、`compiler.compile`、`ModelSettings`
- [运行期与变量视图](/api/core/runtime/index)：`RuntimeInstance` 与各变量视图
- 概念页[声明式建模](/guide/concepts/modeling)：声明函数的职责与完整路径的组成
