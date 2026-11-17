# Runtime 变量视图与调用 ABI

运行时 ABI 规定模型路径如何映射到数组切片、默认值如何补齐，以及一次函数调用返回什么；用户侧运行方式见[运行模型教程](../../../guide/components/core/04-run.md)。

## 源码阅读表

| 源码（相对 `packages/fly_ruler`） | 阅读重点 |
| --- | --- |
| `python/fly_ruler_core/runtime/instance.py`、`functions.py` | `RuntimeInstance`、结果 tuple、状态配对和默认值 |
| `python/fly_ruler_core/runtime/variable.py` | 完整路径解析、扁平 pack/unpack、shape 校验 |
| `python/fly_ruler_core/runtime/backend.py` | NumPy、CasADi DM/SX/MX 与 JAX 数组语义 |
| `python/fly_ruler_core/runtime/batch.py`、`native.py` | 固定批维、可变时长流的 shape 校验与扩展边界 |
| `python/fly_ruler_core/codegen/python/templates/system_functions.jinja2` | continuous/discrete 的步前步后取值时序 |
| `python/fly_ruler_core/codegen/python/templates/discrete_fn.jinja2`、`so3_helpers.jinja2` | 可变时长流、RK 离散推进与流形积分实现 |
| `python/fly_ruler_core/integrator/_tableau.py`、`_catalog.py` | RK 数学定义与只读方法目录，供生成期使用 |

## 已发布目标的执行契约

`TargetProgram.description.entries` 是绑定前可读的入口事实，JSON 描述中的 入口只通过 `execution.entries` 描述。每个 `EntryContract` 给出 `available`、`symbol`、按顺序的 `arguments/results`、`time_semantics` 和 `duration_constraint`；每个 `ArgumentContract` 给出名字、规范空间键、shape、共享 shape、dtype 和单位。`space=None` 表示时间参数，不是另一个变量空间。纯 `ModelProgram` 只有数学能力，没有已发布入口。

形状描述运行适配层的规范调用边界：NumPy/JAX 和标量 native 为 `(N,)`，CasADi 为 `(N, 1)`，native batch 为 `(B, N)`。批量 u/p 支持 `(N,)` 共享输入，t0 支持共享标量；批量 flow 的 duration_s 严格为 `(B, 1)`，不提供共享形状。JAX 浮点精度由运行环境配置，契约标为 `jax_float`；其他内置入口为 float64。C++ 与 PX4 共享模型包装提供 continuous/discrete/constrain/flow，以及图中实际可用的 observe；工程契约记录 C++ 方法名和扁平缓冲形状。`execution.version=1` 固定执行语义及字段版本，C++ 通过 `execution().version` 读取同一值；能力标志只来自 entries，不另存 observe 标志。

## 路径、布局与行优先数组

编译计划是布局事实源。每个变量记录 `path`、原始声明 `dim`、`start`、`size` 和元数据；`VariableView.build` 按这些连续切片打包，`read` 按同一切片还原。N 维值 reshape 使用 NumPy/CasADi/JAX 的行优先约定：对形状 `(2, 3)` 的矩阵，扁平顺序是第一行三个元素再接第二行三个元素。向量 ABI 是一维 `(D,)`，不是列向量 `(D, 1)`；后端内部需要列向量时由 CasADi 适配，不改变公共变量视图。

完整路径是唯一身份，`keys` 返回完整路径。用户可以用唯一短名称便捷取值；重复短名称会被所属路径限定，例如 `left.position` 与 `right.position`，而非静默覆盖。显式完整路径总是可用于映射输入。未知键、歧义名称和 shape/元素数不匹配在构造阶段报错。默认未提供的输入空间变量由零填充；参数空间的声明默认值在 `p.default()` 与编译模型默认参数中使用，未声明默认的参数补零。`x`、`xd` 的默认状态由 plan 中的状态默认记录供视图读取。

## 状态存储与 SO(3) 切空间

连续状态 `x` 存储的是流形表示，`xdot` 保存对应切空间坐标，两者不能按数组长度相等作为普遍假设。四元数存储维度为 4、切向速度为 3；旋转矩阵存储为 row-major 的 3×3（9 个标量）、切向速度仍为 3。`ModelLayout.state_pairs` 按路径把 `x` 与 `xdot` 配对，并携带 manifold/representation 元数据。普通向量状态则按其自身维度积分。

离散函数把连续状态的切向导数乘 tableau 权重与 `dt` 后应用于状态。SO(3) 状态使用单独的 `so3_integrator`：`rkmk` 在局部切空间组合增量后经群指数映射更新；`projected` 先作投影和归一化。不能把旋转矩阵当作九个独立欧氏状态积分，也不能把四元数的 4 个存储坐标当成四维角速度。

## 函数调用时序与结果

`continuous_fn(t0, x0, xd0, u, p)` 返回 `ContinuousResult(xdot, xd_next, y, effects)`。`xdot` 与 `y/effects` 是在 `t0`、`x0`、`xd0` 下计算的当前时刻结果；`xd_next` 是离散状态更新函数在同一输入下给出的下一离散状态。这个函数不推进连续状态。

`discrete_fn(t0, x0, xd0, u, p)` 内联所选 RK 积分器，在各 stage 计算状态导数，得到 `x_next`；随后在 `t0 + dt` 用**新的连续状态 `x_next`** 与**调用前的离散状态 `xd0`** 求输出 `y`、effects 和 `end` 更新候选；`start` 候选在积分前以 `(t0, x0, xd0, u, p)` 求值，两组候选在端点同时组成 `xd_next`。同一次调用里 `xd_next` 不会再代回输出表达式，所以依赖连续状态的输出是新值、依赖离散状态的输出仍是旧值；返回的 `DiscreteResult(x_next, xd_next, y, effects)` 因此不是单一状态时刻的快照。需要记录步前观测时应调用 `continuous_fn` 或自行保留输入状态。`constrain_fn` 只投影状态并返回状态向量，不执行一步积分。

## 可变时长流

`flow_fn(t0, x0, xd0, u, p, duration_s)` 把离散步里的连续推进单独暴露出来：它按运行时给定的时长走同一套内联 tableau，返回新的连续状态向量，不返回 `y`、`effects` 或 `xd_next`，也不提交离散状态。当所有规则均为默认 `end` 时，`discrete_fn` 等价于「`flow_fn(..., dt)` 后接一次端点求值」；存在 `start` 规则时还会在流开始前保留步初候选。它沿用与 `discrete_fn` 相同的积分器：Euler 用阶段时间 `t0`，RK4/RK 各阶段用 `t0 + c*h` 求值，SO(3) 状态在非零步继续走声明的 `rkmk` 或 `projected` 群更新并复合，而不是把存储坐标按欧氏长度相加。

调用契约有四处硬约束：

- 数值时长必须有限且非负；NumPy、CasADi 数值适配、native 和 C++ 对负数、NaN、正负无穷抛出异常。JAX eager 同样检查；CasADi SX/MX 和 JAX tracing/JIT 的定义域由调用方保证，不把符号或 tracer 强行转为宿主数值。`flow_fn` 不自动细分；需要子步时由调用方拆成多次调用。
- 时长为零严格恒等：直接返回传入的 `x0`，既不求动力学，也不执行 `constrain_fn`，零延迟因此可以严格表达为恒等映射。
- 非零时长在段末执行一次 `fr.constrain` 声明的投影，投影输入是段末的新连续状态与调用方传入的 `xd0`。
- `flow_fn` 从不写回离散状态。把一拍拆成两段连续流时，两段读同一个 `xd0`，端点只提交一次下一离散状态；第二段起点传 `t0 + τ`，非自治动力学里的 `fr.time()` 才能取到正确的绝对时间。

两段组合由调用方完成，落在公开函数之上，不构成编译采样图，也不新增系统类型。

对欧氏状态，令运行时时长为 $h>0$，原积分器的 tableau 为 $(a_{ij},b_i,c_i)$，各阶段与端点计算为：

$$
k_i=f\!\left(t_0+c_i h,\;x_0+h\sum_{j<i}a_{ij}k_j,\;xd_0,u,p\right),\qquad
x_{end}=C\!\left(t_0+h,\;x_0+h\sum_i b_i k_i,\;xd_0,u,p\right).
$$

这里 $C$ 是现有约束映射；所有阶段读取同一 $xd_0$。SO(3) 状态的阶段和端点继续使用原有 RKMK 或 projected 群更新，不能把存储坐标代入欧氏加法。本次将原固定步长替换为 $h$，没有改变 tableau 或流形更新算法。$h=0$ 时直接返回 $x_0$，跳过上式与 $C$，因此不需要除以时长，也不会改变越界状态。

CasADi 流以 MX 短路条件调用包裹积分图，并在 SX 组合中保留该调用节点，确保零时长不会计算未选中的积分或投影分支；直接使用 SX 值选择表达式不能保证这一执行语义。NumPy 使用数值分支，JAX 使用 `lax.cond`，各后端的非零分支仍复用同一积分 tableau。

## 单次 batch 的形状

`BatchModel` 规定固定批大小的调用 ABI，native 路径使用固定形状约定。`x`、`xd` 逐行给出 `(B, D)`，其中 `B == batch_size` 且 `D` 是对应空间扁平维数；`u`、`p` 接受共享的一行 `(D,)` 或逐行 `(B, D)`，共享行在调用前按行展开。模型时间 `t0` 接受共享标量或逐行 `(B, 1)`，不接受 `(B,)`。结果同样是一次调用的一组值 `(B, D_out)`。batch variable view 用 `(B, *dim)` 输入路径值，再按每行行优先展平为 `(B, D)`；标量模型 ABI 仍是 `(D,)`。native 批大小由 `NativeBatchTarget` 固定在`TargetDescription` 和 artifact 中。

可变时长流在两条 ABI 上各有一种形状规则。标量 `flow_fn` 的起点时间与时长都必须是标量，多元素数组会被拒绝；结果为 `(n_x,)`。批量 `flow_fn` 的起点时间可以是共享标量，也可以是逐行 `(B, 1)`；时长严格为 `(B, 1)`，不接收 `(B,)` 或标量时长，零行按行恒等；结果为 `(B, n_x)`。原生标量入口与批量入口分别校验这些形状，共享标量起点会被所有行复用，逐行起点不会被首行广播。

`B,T,D` 只适用于调用者或记录层将连续 `T` 次输出堆叠后的时间序列，不是 `BatchModel` 单次调用形状。`_BatchStep`、`_BatchDiscrete`、`_BatchConstrain` 与 `_BatchFlow` 会分别验证输入及结果形状；native loader 也会把一维/二维扩展输出规范到目标 ABI，并拒绝不匹配结果。批大小由 `NativeBatchTarget` 固定在`TargetDescription` 和 artifact 中。

`BatchModel.dump()` 返回自身 target、artifact 键、单实例维度及 `batch_size`；`to_numpy` 保留输入形状。记录与回读可直接绑定该模型，不需要以标量模型替代元数据来源。

## 贯穿例子：2×3 控制矩阵与旋转状态

令参数 `Root.controller::gain` 形状为 `(2, 3)`，状态 `Root.attitude::q` 为四元数，输入 `Root.pilot::stick` 为长度 3。读取 `model.p.build({"Root.controller::gain": G})` 时，`G` 先按行优先压入参数向量对应切片，缺失参数从默认值或零得到；`model.p.read(p)` 再还原 `(2, 3)`。`continuous_fn` 返回长度为 3 的 `Root.attitude::q` 切空间导数，而 `x` 中该四元数占 4 个槽位。对 batch 大小 8 的 native 模型，输入矩阵 `x` 的形状为 `(8, n_x)`，姿态导数形状为 `(8, 3)`；连续 20 步后若自行记录状态轨迹，形状才会是 `(8, 20, n_x)`。

## 关键结构与不变量

- `VariableInfo.start:stop` 与 plan 布局一致；public ABI 的变量向量统一扁平行优先。
- 完整路径是身份，短名仅在无冲突时方便使用，重复名限定所属者。
- 未指定状态/输入等缺省切片补零；参数声明默认值单独保留并可显式覆盖。
- `x` 的 SO(3) 存储空间与 `xdot` 切空间不同；依据 manifold 元数据选择积分实现。
- continuous 输出是步前求值；discrete 输出在连续状态完成一步积分后求值。
- `flow_fn` 只返回连续端点：零时长恒等且不做投影，非零时长在段末投影一次，离散状态始终由调用方提交。
- native batch 的单次张量只有 `(B,D)`；记录器是否堆时间维是调用方职责。
- batch `flow_fn` 的时长严格为 `(B,1)`，起点为共享标量或 `(B,1)`；标量 `flow_fn` 只接受标量时长。

## 修改影响与窄回归

新增变量类型或更改布局要同步 `VariableInfo`、`VariableView`、模型描述、生成器 pack/unpack、native wrapper 与导出布局；变更 SO(3) 表示要同时改 plan 生成、流形积分与所有后端模板。改变结果时序会影响下游仿真循环和记录器，必须检查文档示例的取样时刻。

| 变更 | 最窄回归命令 |
| --- | --- |
| VariableView、path、默认值和 shape | `cd packages/fly_ruler && just test-python-one tests/core/test_variable_space.py`（结果与状态配对另见 `tests/core/test_runtime_contracts.py`） |
| continuous/discrete/flow、RK 或 SO(3) | `cd packages/fly_ruler && just test-python-one tests/core/codegen` |
| 可变时长流 ABI、零流与两段组合 | `cd packages/fly_ruler && just test-python-one tests/core/test_runtime_flow.py`（原生批量形状另见 `tests/core/test_native_flow.py`） |
| batch/native ABI | `cd packages/fly_ruler && just test-python-one tests/core/test_runtime_batch.py` |

Native 编译回归需要本机已准备 CMake/C++ 工具链。运行用户教程可参考[运行模型](../../../guide/components/core/04-run.md)与[表达式教程](../../../guide/components/core/02-expressions.md)。

## C++ 模型事实与初始化

`codegen/casadi/_project_model.py` 从 `ModelProgram` 和同一份有效 `ProjectDescription` 生成静态 C++ 表。工程专属 `types.hpp` 定义非拥有 `ArrayView`、变量与调用契约类型，`Model::settings/layout/execution/generation` 返回库生命周期内的 const 引用。查询不解析部署 JSON；单位、UTF-8 说明、逻辑 dtype、形状、默认值标记和流形表示与 Python 布局一致。状态配对引用静态变量表中的存储和切空间条目；路径查找始终由空间限定。

初始化消费 `program.initialization.defaults`，不自行解释默认值。显式非零值追加到既有 native 资源存储，保留内核资源前缀和原图输入维数；包装层可以拥有初始化数据而内核没有资源参数。缺省和全正零切片由 fill 补齐，负零保持原位模式。构造入口一次装入所有资源：外置资源模型要求显式路径，embedded 和无资源模型使用无参构造。实例构造完成后 initialize 总是可用；initialize 仅复制到调用者缓冲区，不投影状态、不推进时间。

工作数组、内存句柄和资源所有者放在私有 `Impl` 中，公开头文件不包含 CasADi C 头。构造阶段分配，数值阶段复用。带长度视图是唯一数值接口，进入 CasADi 求值前核对全部形状；三空间初始化先检查全部长度，失败时不部分重置。内部通过视图地址调用 CasADi，不暴露第二套裸指针接口；输入输出不得重叠。

真实 CMake 回归通过同一个 C++ 消费者查询事实、初始化、按路径读写与调用数值入口，再和 Python 比对。覆盖两资源模式、无内核资源但有初值、空空间、大默认值、非单位四元数初态、Bool 诊断、有符号零、UTF-8／NUL 说明、边界错误、实例隔离和有效调用的分配计数。

## C++ 五入口的发射与调用

`codegen/casadi/project.py` 先完成 native lowering，再从实际图的 observe/flow 建立 `ProjectDescription.entries`，同一描述产生 JSON 与 C++ 静态契约。C 单元计划收录全部可用入口；flow 的入参顺序为 t0/x/xd/u/p/duration，存在数值资源时在 duration 后追加资源地址。模板按入口实际的 `*_work()` 尺寸分配指针和数值暂存区，flow 与其他入口的 checkout/release 生命周期均由每个实例的 Impl 管理。PX4 模块使用同一包装，不宣称模块主循环会自动调用 flow。

C++ 的 `flow(t0,x,xd,u,p,duration_s,x_flow)` 只输出连续状态。带长度重载在调用前检查所有缓冲区；入口先检查时长。零时长直接复制输入 x（空空间无需访问地址），不进入 CasADi 内核、RHS 或约束，也不改变线程浮点模式。非零时长复用保存图，按所选积分器走一次指定时长，不按 model.dt 拆分；不存在观测、效应或离散候选求值。失败的时长和长度检查不会改写输出。

### 工程级链接隔离

`SourceProject.description.cpp` 是消费边界：包含公共头路径、限定模型类型、构造方式、接口版本和私有 C 符号前缀。完整工程 key 形成 `flyruler::generated::p_<key>::Model`、`include/flyruler/generated/p_<key>/model.hpp` 与 `flyruler::p_<key>` CMake alias；模型支持类型也在该工程内，不定义全局共享 ABI。`Model::Buffer/ConstBuffer/VariableSpace/VariableInfo` 等嵌套别名供通用模板使用。显示名与 ROS 节点实例名不参与符号拼接。

C 发射器在现有 AST 定义/依赖计划上重绑定函数、数据、内联及内存管理入口，`units/plan.json` 同时记录逻辑入口名、物理符号和工作区尺寸。源码字符串和数值载荷不做文本替换。独立工程使用 `frp_<key>_`，Python native 目标使用 `frn_<key>_`；资源加载器、配置常量、miniz 外部定义和 objcopy 的 start/end/size 符号独立隔离。生成器身份包含 vendor C 源码和符号清单。

实例工作区不共享。不同实例可并行执行，同一实例串行；状态、输入、参数、时间与输出缓冲由调用方拥有。初始化资源和固定资源构造后只读。CMake 只公开模型 include 目录，资源宏和 vendor 头保持 PRIVATE；同一源码工程在一个构建中添加一次，多实例复用数学库。
