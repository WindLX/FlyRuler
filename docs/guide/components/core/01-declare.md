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
- `fr.effects(command_norm=fr.math.norm(command))` 声明派生量：它随一次调用算出来，但不参与状态推进，也不进入状态向量。
- `fr.output("response", response)` 把表达式暴露成块的输出端口。

块函数体里只应该出现声明函数与符号运算。声明期没有数值，所以 `if x > 0`、`np.array(...)`、读写文件这些写法都不成立；需要在运行期做的判断，用 `fr.math` 里的条件算子表达，或者放到调用者一侧。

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
| `fr.effects` | 一次调用的派生量 | `model.effects.read(result.effects, by="path")` |
| 普通 `fr.output` | 输出 | `model.y.read(result.y, by="path")` |

`fr.jacobian` 声明的是一段符号 Jacobian，它同样通过导出量对外可见：

```python
effectiveness = fr.jacobian(output=inner.response, wrt=command, name="effectiveness")
fr.export(response=inner.response, effectiveness=effectiveness)
```

只有符号后端会真的把这段 Jacobian 算出来。`examples/core/dsl.py` 因此在打印前判断 `model.backend.name != "numpy"`：NumPy 后端上这个导出量没有值，CasADi 与 JAX 后端会给出控制效能矩阵。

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

- [声明接口](/api/core/basic)：`fr.block`、`fr.system`、`fr.input`、`fr.state`、`fr.dynamics`、`fr.constrain`、`fr.effects`、`fr.output`、`fr.export`、`fr.jacobian`
- [编译器与编译计划](/api/core/compiler/index)：`Compiler`、`CompilerSpec`
- [运行期与变量视图](/api/core/runtime/index)：`CompiledModel` 与各变量视图
- 概念页[声明式建模](/guide/concepts/modeling)：声明函数的职责与完整路径的组成
