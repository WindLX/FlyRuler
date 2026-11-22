# 运行与变量视图

编译并绑定后得到的 `RuntimeInstance` 包含一组无状态的数值执行函数，以及按完整路径寻址的变量视图。运行期通常只做三件事：**构造输入与初态向量 → 调用执行函数推进 → 按路径读出结果**。

对应示例：`packages/fly_ruler/examples/core/runtime.py`、`packages/fly_ruler/examples/core/flow.py`。

## 最小可运行示例

先声明一个带向量状态、派生量与约束的块：

<<< @/../packages/fly_ruler/examples/core/runtime.py#04-run-1

编译、构造向量并推进一步：

<<< @/../packages/fly_ruler/examples/core/runtime.py#04-run-2

调用 `model.x.build()` / `model.xd.build()` 时，声明了 `default=...` 的状态会自动填入默认初态，其余状态默认填零；传入字典可按完整路径覆盖指定项。

## 五个执行函数的分工

| 函数 | 返回值 | 典型用途 |
| --- | --- | --- |
| `model.discrete_fn(t, x, xd, u, p)` | `DiscreteResult(x_next, xd_next, y, effects)` | 推进一个步长 `dt`，同时返回新连续状态与新离散状态 |
| `model.continuous_fn(t, x, xd, u, p)` | `ContinuousResult(xdot, xd_next, y, effects)` | 仅求导数、离散候选与当前输出，不推进连续状态 |
| `model.observe_fn(t, x, xd, u, p)` | 输出向量 `y` | 仅计算输出及其依赖分支，跳过无关动力学与效应 |
| `model.flow_fn(t, x, xd, u, p, duration_s)` | 新连续状态 `x_next` | 按运行时指定时长推进连续状态，保持 `xd` 不变 |
| `model.constrain_fn(t, x, xd, u, p)` | 投影后状态 | 单独施加 `fr.constrain` 声明的状态投影 |

::: tip 选择合适的观测入口

只需要读取当前输出（如端点测量、绘图或接入外部求解器）时，优先调用 `model.observe_fn`：它只执行输出所需的计算切片，跳过无关的动力学与 `effects`。需要同时取得导数和下一步离散候选时再使用 `continuous_fn`。

:::

<<< @/../packages/fly_ruler/examples/core/runtime.py#observe

## 可变时长物理流 {#可变时长物理流}

当一步之内需要在中间时刻切换控制输入（例如模拟延迟 $\tau$）时，可以使用 `model.flow_fn(t0, x, xd, u, p, duration_s)` 按任意非负有限时长推进连续状态：

- `duration_s=0` 时严格返回原状态 `x`（不求动力学也不做投影），可直接表达零延迟。
- `duration_s > 0` 时复用编译期选定的积分器（含 SO(3) 群更新）推进并在段末执行 `fr.constrain` 投影，同时保持离散状态 `xd` 不变。

下面的示例将一拍 $\Delta$ 拆成两段物理流：前 $\tau$ 用旧指令，后 $\Delta-\tau$ 用新指令，两段共享同一个旧离散状态，最后在端点调用 `continuous_fn` 求观测与下一步离散状态：

<<< @/../packages/fly_ruler/examples/core/flow.py#04-run-flow-1

<<< @/../packages/fly_ruler/examples/core/flow.py#04-run-flow-2

::: tip 步初采样与混合时序

如果离散更新规则使用了 `sample_at="start"`，连续状态与离散状态的配合顺序见[混合状态的采样时刻](/guide/concepts/state-timing)。

:::

## 变量视图与元数据

`x`、`xdot`、`xd`、`u`、`p`、`y`、`effects` 均提供一致的变量视图接口：

| 成员 | 作用 |
| --- | --- |
| `keys`、`names`、`total_size` | 全部完整路径、变量名列表与平坦向量总长度 |
| `build({...})` | 按完整路径或 `VariableInfo` 构造后端向量（未指定项取默认值或零） |
| `read(flat, by="path")` | 将平坦向量拆回字典（默认按变量名索引，推荐传入 `by="path"`） |
| `info(path)`、`view[path]` | 获取单个变量的 `VariableInfo`（含 `dim`、`unit`、`description`、`slice` 等） |
| `resolve(name)`、`slice_for(path)` | 由变量名反查路径列表、由路径获取向量切片 |
| `layout_rows()` | 遍历全部变量的完整元数据表 |

模型实例上还提供 `model.backend.name`、`model.dt`、`model.n_x` / `n_xd` / `n_u` / `n_p` / `n_y` / `n_e` 以及 `model.param_defaults` 等快捷只读属性。

::: details 进阶：模型自省、产物定位与 CasADi 符号视图

- **布局与初始化**：`model.layout`（来自 `model.program.layout`）记录规范变量空间与执行顺序；`model.program.initialization.vector("x")` 返回按规范布局打包的初始向量。
- **产物与优化报告**：`model.target_program.description` 记录目标后端、ABI 与内容身份；`model.artifact.files` 定位生成源码；`model.optimization` 查看依赖裁切报告；`model.dump()` 打印摘要。
- **CasADi 符号视图**：CasADi 后端额外提供 `model.sx` 与 `model.mx`，它们的视图可构造 `ca.SX.sym` / `ca.MX.sym` 符号输入并调用同一套执行函数，便于嵌入优化器或计算高阶导数。

:::

## 常见报错排查

| 现象 | 排查方向 |
| --- | --- |
| 构造出的向量全零 | 确认传入字典使用的是完整路径（`Root.plant::x` 而非短名），并检查是否覆盖了默认值 |
| 参数修改未生效 | 确认使用 `model.p.build({...})` 生成新向量后传入执行函数 |
| 不同后端返回的数组类型不一致 | 比较或绘图前用 `model.to_numpy(value)` 统一转换为宿主 NumPy 数组 |
| 批量视图形状报错 | `BatchModel` 中 `x`/`xd` 形状为 `(B, D)`，`u`/`p` 可共享 `(1, D)` 或逐行 `(B, D)`，切换批大小时重新调用 `batched(batch_size=...)` |

## 下一步

- [混合状态的采样时刻](/guide/concepts/state-timing)：理解连续状态与离散状态在单步内的先后顺序
- [编排仿真循环](/guide/runtime/loops)：用 `SyncLoop` 与 `AsyncRealtimeLoop` 组织多任务调度
- [记录与回读](/guide/runtime/recording)：将每步结果写入 Parquet 并按路径读回
- [运行期 API](/api/core/runtime/)：`RuntimeInstance`、`VariableView` 与 `BatchModel` 完整签名
- [用实体操纵杆驱动模型输入](/guide/components/fly_stick/06-model-integration)：把设备轴映射到模型输入路径
