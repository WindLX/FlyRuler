# 运行与变量视图

编译出来的 `CompiledModel` 是一组打包好的数值函数，加上一层按名字和路径寻址的变量视图。运行期的工作基本就是这三件事：把初值、参数和输入装进平坦向量，调用函数推进模型，再把结果按路径读回来。

对应示例：`packages/fly_ruler/examples/core/runtime.py`（对应当前示例目录里的 `core.runtime` 主题）。

## 最小可运行

先看一个带向量状态、effects 与约束的块：

<<< @/../packages/fly_ruler/examples/core/runtime.py#04-run-1

`fr.math.stack([...])` 把两个标量拼成向量，`fr.constrain({state: state})` 在这里是恒等约束（示例用它演示约束通道），`fr.effects(energy=...)` 声明一个派生量。编译与一次调用：

<<< @/../packages/fly_ruler/examples/core/runtime.py#04-run-2

三个函数的分工是固定的：

| 函数 | 返回 | 用途 |
| --- | --- | --- |
| `model.discrete_fn(t, x, xd, u, p)` | `DiscreteResult(x_next, xd_next, y, effects)` | 推进一步，同时更新连续状态与离散状态 |
| `model.continuous_fn(t, x, xd, u, p)` | `ContinuousResult(xdot, xd_next, y, effects)` | 只算导数，不推进状态 |
| `model.constrain_fn(t, x, xd, u, p)` | 投影后的状态 | 单独施加 `fr.constrain` 声明的约束 |

四个参数向量的顺序不能记错：完整路径寻址用 `{"Root::force": [1.5]}` 这样的字典构造输入，参数用 `model.p.default()` 取默认值向量，离散状态没有声明时 `model.xd.build()` 给出空向量。

连续状态和离散状态可分别在 `fr.state(..., default=...)`、`fr.dstate(..., default=...)` 中声明默认初态。`model.x.build()` 与 `model.xd.build()` 会采用这些值；向 `build({...})` 提供的值优先覆盖默认，未声明默认的状态仍填零。初态不是运行参数，也不会在每次推进时重新应用；符号视图、批量视图和保存后恢复的模型遵循同一规则。

## 变量视图与元数据

`x`、`xdot`、`xd`、`u`、`p`、`y`、`effects` 都是变量视图，接口一致：

| 成员 | 说明 |
| --- | --- |
| `keys`、`names`、`total_size` | 全部路径、全部变量名与平坦向量长度 |
| `build({...})` | 按路径或 `VariableInfo` 构造平坦向量，未给出的项用默认值或零填充 |
| `read(flat, by="path")` | 把平坦向量拆回字典；不传 `by="path"` 时按变量名索引 |
| `info(path)`、`view[path]` | 取单个变量的 `VariableInfo` |
| `resolve(name)`、`slice_for(path)` | 由变量名查路径列表、由路径查切片 |
| `layout_rows()` | 遍历全部变量的元数据 |

`VariableInfo` 上带着 `name`、`path`、`dim`、`unit`、`description`、`start`、`stop`、`size`、`slice`、`has_default`、`manifold`、`representation`——声明时写的单位与描述会一路保留到这里，界面与记录文件直接复用它们。模型层面还有一批直接的读数：`model.backend.name`、`model.dt`、`model.n_x` / `n_xd` / `n_xdot` / `n_u` / `n_p` / `n_y` / `n_e`，以及 `model.param_defaults`、`model.state_pairs`、`model.settings`、`model.optimization`、`model.artifact`。`model.settings.prune_unused` 与只读的 `model.optimization` 报告说明这份生成代码保留了多少计算，详见[编译与后端](03-compile.md#依赖裁切与优化报告)。

## 模型自省与 CasADi 符号视图

`model.description` 给出模型名、执行顺序与各变量空间的描述，`ModelDescription.from_plan(model.inspect.raw_plan, name=...)` 能从计划重建同一份描述；`model.provenance` 说明这个模型是哪个后端、哪份 artifact 键产出的，`model.inspect` 暴露 sources、program_sources、system_ir、raw_plan、runtime_files 与 assets，`model.dump()` 打出一份完整快照。排查「跑的是不是我以为的那份东西」时先看这些。

CasADi 后端额外提供 `model.sx` 与 `model.mx` 两个符号视图：它们的 `x` / `u` / `p` 视图可以 build 出 `ca.SX.sym(...)` / `ca.MX.sym(...)` 符号量，再调用同一套 `discrete_fn` / `continuous_fn` / `constrain_fn`，用来做线性化、求解器集成或把它嵌进更大的 CasADi 图。`model.functions` 与 `model.function_set` 则给出更底层的函数对象（`numeric`、`sx`、`mx`、`continuous`、`constrain`、`discrete`）。

## 边界与常见坑

| 现象 | 先查什么 |
| --- | --- |
| 结果全零 | `build` 里没给的项用默认值或零填充；确认路径写对，尤其是块内变量要带实例前缀 |
| 路径拼错 | 用 `model.x.keys` 打印真实路径，再对照 `Root::u`（根）与 `Root.plant::state`（块内）的规则 |
| 参数没生效 | 参数要用 `model.p.build({...})` 覆盖默认值；直接传 `model.p.default()` 就是全默认 |
| 想按变量名取值 | `read(x)` 不带 `by="path"` 时按名字索引；两种索引方式不要混用 |
| 返回的数组类型不对 | 各后端数组类型不同，用 `model.to_numpy(...)` 转成宿主 NumPy 再断言或画图 |
| 不知道跑的是哪份产物 | 看 `model.provenance`（kind/backend/key）与 `model.artifact`、`model.inspect` |
| 需要符号量 | 用 CasADi 后端的 `model.sx` / `model.mx` 视图，不要对数值数组做符号运算 |

## 这一章用到的 API

- [运行期与变量视图](/api/core/runtime/index)：`CompiledModel`、`VariableView`、`VariableInfo`、`ModelDescription`
- [批量运行](/api/core/runtime/index)：`BatchModel`、`BatchVariableView`
- [运行期返回值](/api/core/runtime/index)：`DiscreteResult`、`ContinuousResult`
- [API 参考总览](/api/core/index)：模块级导出与别名
- [编译产物](/api/core/artifacts/index)：`model.artifact` 与 inspect 结果
