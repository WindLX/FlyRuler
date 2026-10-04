# Runtime 变量视图与调用 ABI

运行时 ABI 规定模型路径如何映射到数组切片、默认值如何补齐，以及一次函数调用返回什么；用户侧运行方式见[运行模型教程](../../../guide/components/core/04-run.md)。

## 源码阅读表

| 源码（相对 `packages/fly_ruler`） | 阅读重点 |
| --- | --- |
| `python/fly_ruler_core/runtime/model.py`、`functions.py` | `CompiledModel`、结果 tuple、状态配对和默认值 |
| `python/fly_ruler_core/runtime/variable.py` | 完整路径解析、扁平 pack/unpack、shape 校验 |
| `python/fly_ruler_core/runtime/backend.py` | NumPy、CasADi DM/SX/MX 与 JAX 数组语义 |
| `python/fly_ruler_core/runtime/batch.py`、`native.py` | 固定批维、shape 校验与扩展边界 |
| `python/fly_ruler_core/codegen/python/templates/system_functions.jinja2` | continuous/discrete 的步前步后取值时序 |
| `python/fly_ruler_core/codegen/python/templates/discrete_fn.jinja2`、`so3_helpers.jinja2` | RK 离散推进与流形积分实现 |
| `python/fly_ruler_core/integrator/tableau.py` | RK tableau 注册表 |

## 路径、布局与行优先数组

编译计划是布局事实源。每个变量记录 `path`、原始声明 `dim`、`start`、`size` 和元数据；`VariableView.build` 按这些连续切片打包，`read` 按同一切片还原。N 维值 reshape 使用 NumPy/CasADi/JAX 的行优先约定：对形状 `(2, 3)` 的矩阵，扁平顺序是第一行三个元素再接第二行三个元素。向量 ABI 是一维 `(D,)`，不是列向量 `(D, 1)`；后端内部需要列向量时由 CasADi 适配，不改变公共变量视图。

完整路径是唯一身份，`keys` 返回完整路径。用户可以用唯一短名称便捷取值；重复短名称会被所属路径限定，例如 `left.position` 与 `right.position`，而非静默覆盖。显式完整路径总是可用于映射输入。未知键、歧义名称和 shape/元素数不匹配在构造阶段报错。默认未提供的输入空间变量由零填充；参数空间的声明默认值在 `p.default()` 与编译模型默认参数中使用，未声明默认的参数补零。`x`、`xd` 的默认状态由 plan 中的状态默认记录供视图读取。

## 状态存储与 SO(3) 切空间

连续状态 `x` 存储的是流形表示，`xdot` 保存对应切空间坐标，两者不能按数组长度相等作为普遍假设。四元数存储维度为 4、切向速度为 3；旋转矩阵存储为 row-major 的 3×3（9 个标量）、切向速度仍为 3。`ModelDescription.state_pairs` 按路径把 `x` 与 `xdot` 配对，并携带 manifold/representation 元数据。普通向量状态则按其自身维度积分。

离散函数把连续状态的切向导数乘 tableau 权重与 `dt` 后应用于状态。SO(3) 状态使用单独的 `so3_integrator`：`rkmk` 在局部切空间组合增量后经群指数映射更新；`projected` 先作投影和归一化。不能把旋转矩阵当作九个独立欧氏状态积分，也不能把四元数的 4 个存储坐标当成四维角速度。

## 函数调用时序与结果

`continuous_fn(t0, x0, xd0, u, p)` 返回 `ContinuousResult(xdot, xd_next, y, effects)`。`xdot` 与 `y/effects` 是在 `t0`、`x0`、`xd0` 下计算的当前时刻结果；`xd_next` 是离散状态更新函数在同一输入下给出的下一离散状态。这个函数不推进连续状态。

`discrete_fn(t0, x0, xd0, u, p)` 内联所选 RK 积分器，在各 stage 计算状态导数，得到 `x_next`；随后使用 `t0 + dt`、`x_next`、约束后的离散状态完成最终输出，因此返回 `DiscreteResult(x_next, xd_next, y, effects)` 中输出对应步后状态。需要记录步前观测时应调用 `continuous_fn` 或自行保留输入状态，不能误把 discrete 输出视为步前量。`constrain_fn` 只投影状态并返回状态向量，不执行一步积分。

## 单次 batch 的形状

`BatchModel` 是固定大小 native batch ABI。每次调用输入 `(B, D)`，其中 `B == batch_size` 且 `D` 是对应空间扁平维数；模型时间 `t0` 是共享标量，不能传 `(B,)` 时间数组。结果同样是一次调用的一组值 `(B, D_out)`。batch variable view 用 `(B, *dim)` 输入路径值，再按每行行优先展平为 `(B, D)`；标量模型 ABI 仍是 `(D,)`。

`B,T,D` 只适用于调用者或记录层将连续 `T` 次输出堆叠后的时间序列，不是 `BatchModel` 单次调用形状。`_BatchStep`、`_BatchDiscrete` 与 `_BatchConstrain` 会分别验证输入及结果形状；native loader 也会把一维/二维扩展输出规范到目标 ABI，并拒绝不匹配结果。批大小由 `NativeBatchTarget` 固定在编译 provenance 和 artifact 中。

`BatchModel.dump()` 返回自身 target、artifact 键、单实例维度及 `batch_size`；`to_numpy` 保留输入形状。记录与回读可直接绑定该模型，不需要以标量模型替代元数据来源。

## 贯穿例子：2×3 控制矩阵与旋转状态

令参数 `Root.controller::gain` 形状为 `(2, 3)`，状态 `Root.attitude::q` 为四元数，输入 `Root.pilot::stick` 为长度 3。读取 `model.p.build({"Root.controller::gain": G})` 时，`G` 先按行优先压入参数向量对应切片，缺失参数从默认值或零得到；`model.p.read(p)` 再还原 `(2, 3)`。`continuous_fn` 返回长度为 3 的 `Root.attitude::q` 切空间导数，而 `x` 中该四元数占 4 个槽位。对 batch 大小 8 的 native 模型，输入矩阵 `x` 的形状为 `(8, n_x)`，姿态导数形状为 `(8, 3)`；连续 20 步后若自行记录状态轨迹，形状才会是 `(8, 20, n_x)`。

## 关键结构与不变量

- `VariableInfo.start:stop` 与 plan 布局一致；public ABI 的变量向量统一扁平行优先。
- 完整路径是身份，短名仅在无冲突时方便使用，重复名限定所属者。
- 未指定状态/输入等缺省切片补零；参数声明默认值单独保留并可显式覆盖。
- `x` 的 SO(3) 存储空间与 `xdot` 切空间空间不同；依据 manifold 元数据选择积分实现。
- continuous 输出是步前求值；discrete 输出在连续状态完成一步积分后求值。
- native batch 的单次张量只有 `(B,D)`；记录器是否堆时间维是调用方职责。

## 修改影响与窄回归

新增变量类型或更改布局要同步 `VariableInfo`、`VariableView`、模型描述、生成器 pack/unpack、native wrapper 与导出布局；变更 SO(3) 表示要同时改 plan 生成、流形积分与所有后端模板。改变结果时序会影响下游仿真循环和记录器，必须检查文档示例的取样时刻。

| 变更 | 最窄回归命令 |
| --- | --- |
| VariableView、path、默认值和 shape | `cd packages/fly_ruler && just test-python-one tests/core/test_variable_space.py`（结果与状态配对另见 `tests/core/test_runtime_contracts.py`） |
| continuous/discrete、RK 或 SO(3) | `cd packages/fly_ruler && just test-python-one tests/core/codegen` |
| batch/native ABI | `cd packages/fly_ruler && just test-python-one tests/core/test_runtime_batch.py` |

Native 编译回归需要本机已准备 CMake/C++ 工具链。运行用户教程可参考[运行模型](../../../guide/components/core/04-run.md)与[表达式教程](../../../guide/components/core/02-expressions.md)。
