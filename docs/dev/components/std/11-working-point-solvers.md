# 配平与线性化的工作点流程

本章追踪 `TrimSolver` 与 `LinearizationSolver` 如何从完整变量键集合构造未知量、约束、工作点和 Jacobian，并说明 SX、DM 与 NumPy 在实现中的边界。

## 阅读顺序

| 顺序 | 源码（相对 `packages/fly_ruler`） | 重点 |
| --- | --- | --- |
| 1 | `python/fly_ruler_std/runtime/trim/spec.py` | 配平目标、固定值、边界、初值和求解器配置 |
| 2 | `python/fly_ruler_std/runtime/trim/solver.py` | 键验证、向量尺寸、z 拼接、约束/目标、SO(3) 约束及返回值 |
| 3 | `python/fly_ruler_std/runtime/trim/result.py` | 成功标志、数值结果和键顺序 |
| 4 | `python/fly_ruler_std/runtime/linearize/spec.py` | 操作点、所选变量、参数覆盖与状态映射 |
| 5 | `python/fly_ruler_std/runtime/linearize/solver.py` | Jacobian、输出/导数求值、有限数检查和状态变换 |
| 6 | `python/fly_ruler_std/runtime/linearize/result.py` | A/B/C/D、T 和键的结果语义 |
| 7 | `python/fly_ruler_core/runtime/instance.py`、`runtime/variable.py`、`runtime/backend.py` | CasADi 模型视图、变量构建与数组转换 |

## 键、尺寸与配平未知量

两个求解器构造时都先要求 CasADi 编译模型，再按相应类别验证完整路径。配平检查状态 `x`、状态导数 `xdot`、输入 `u`、输出 `y`、参数 `p`；线性化检查 `x`、`u`、`y`、参数以及映射两端。名字相同但路径类别不符仍会报 `KeyError`。求解器用模型变量 infos 得到每个键的 size，再依 `model.x.keys`、`u.keys` 等的顺序累积切片；输入字典顺序不会重排向量。

配平的优化向量固定为 `z = [x; u]`，离散状态 `xd` 不在未知向量中，而是在 `continuous_fn` 调用时置零；时间也取零。参数通过 `model.p.build` 以模型默认值加 `TrimSpec.param_value` 覆盖构造，输出和状态导数由同一次符号模型表达式计算。SO(3) 存储状态另加流形约束：四元数单位范数；旋转矩阵通过前两列正交归一并让第三列等于叉积来限定右手正交基。若某个流形状态被固定值约束固定，则跳过它的附加流形约束，但显式固定的初值会先进行单位范数或正交性检查。

`state_value`、`input_value`、`output_value` 产生等式；其中值为 `None` 表示不固定该变量。`state_derivative` 将指定导数约束到目标，默认常见目标为零；状态、输入、输出 bounds 分别产生区间约束，`None` 边界变成无穷界。未指定约束不代表变量被固定。目标函数是输入向量的加权平方，加上未在 `state_derivative` 中指定的各状态导数加权平方；因此“配平”来自约束与目标共同定义，而不是单独将所有状态导数强制归零。

初值 `z0` 默认为全零；`initial_guess` 覆盖相应状态或输入片段，非空 `state_value` 在没有单独初值时也作为状态初值。未显式提供的 SO(3) 初值改为单位四元数或单位矩阵。标量目标/界会广播到该键尺寸，向量则必须恰好匹配元素数。调用求解器前，代码先计算目标、约束、目标梯度和约束 Jacobian，并对非有限值抛出带路径标签的 `ValueError`。

## 一个可手算的小矩阵

考虑单状态模型 `xdot = -x + u`、`y = x + 2u`，路径分别为 `Root.plant::x`、`Root::command`、`Root.plant::y`。设配平约束 `y=3`，令 `u` 作为自由变量（`input_value={"Root::command": None}`），不约束状态导数，则 `z=[x,u]`，`g(z)=x+2u-3=0`，目标是 `0.01 u² + 0.01(-x+u)²`。它说明输出约束、稳态目标和输入惩罚共同决定解；把 `state_derivative={"Root.plant::x": 0}` 加入则变成 `-x+u=0` 的硬约束。变量的实际切片位置仍由模型 keys 决定，不能假定本例的简短布局适用于多块模型。

## 线性化工作点、Jacobian 与状态变换

`LinearizationSpec.x_op`、`u_op` 用完整路径填操作点；未填分量补零。`p_override` 按参数路径覆盖默认值。`x_keys`、`u_keys`、`y_keys` 的列表顺序就是所选子向量顺序；`None` 或空列表回退为模型完整键序。求解器构造全状态、全输入符号向量，在操作点处计算 `xdot` 与 `y`，再分别取：

```text
A = ∂xdot_selected / ∂x_selected    B = ∂xdot_selected / ∂u_selected
C = ∂y_selected / ∂x_selected       D = ∂y_selected / ∂u_selected
```

对于上例，`A=[-1]`、`B=[1]`、`C=[1]`、`D=[2]`，与选择的工作点无关，因为模型为线性仿射表达式。非线性模型的矩阵则是该工作点局部 Jacobian，而不是全域常数。注意实现对 `xdot_selected` 和 `y_selected` 的构造会使用所选状态键顺序对应的片段；选择子集时应验证所需动力学依赖仍得到预期矩阵语义。

`state_mapping={x_key: y_key}` 表示用输出分量作为新状态坐标。源与目标尺寸必须相等；实现对所映射输出对全选线性化状态求导，以这些导数行替换单位变换矩阵 `T` 中对应状态行，然后计算 `A=T A0 T⁻¹`、`B=T B0`、`C=C0 T⁻¹`、`D=D0`。`T` 不可逆会由矩阵求逆失败；映射的输出路径还必须出现在参与线性化的输出 keys 中，否则下标无法对应。结果显式返回 `use_state_transform`、`T` 与映射字典，方便调用者理解坐标已变换。

## SX、DM 与数值返回边界

此实现建立的是 CasADi SX 符号量：配平创建 `SX` 的 `x`、`u`、时间和离散状态；线性化同样使用 SX 并调用 CasADi `jacobian`。模型参数用 `p.build` 从普通 Python/NumPy 覆盖值构成 CasADi 后端值（DM 数组），再经模型数值转换参与符号函数求值。NLP 求解器接收 SX 目标、约束和初值；最终最优变量、函数输出和 Jacobian 经 `model.to_numpy` 转为 NumPy 数组。

不要把 NumPy 运算插入要求 CasADi 对输入求导的表达式路径，也不要对 SX/DM 做 Python 布尔判断。SX 是表达式构造对象，DM 是数值常量/结果载体，NumPy 是求解边界的具体数值输入输出；`model.mx` 是 core 提供的另一符号视图，但这两个 std 求解器的当前实现明确走 `model.sx` 和 SX，不意味着任意 MX 模型/API 都受它们支持。非 CasADi 后端在构造时 `TypeError` 拒绝。

## 成功、失败与独立核验

配平返回 `TrimResult.success`、原始 `stats`、最优 `x_opt/u_opt`、该点重新评估的 `y_opt/x_dot_opt` 和完整 keys。求解器统计失败时仍返回 `success=False` 和求解器产出的向量，调用方不得只看数值“像不像”就视为成功；构造期键错误、非法 shape、SO(3) 初值错误、初值非有限值或 CasADi NLP 构造错误则会抛异常。线性化只在各 Jacobian、输出和导数有限时返回，非有限值会抛 `ValueError`；正常返回 `success=True`。

独立验证不要用求解器自己生成的 A/B/C/D 当基准：对小线性模型手算矩阵；对非线性模型在工作点附近取独立有限差分，对比每列 `f(x+εeᵢ,u)-f(x,u)` 与 Jacobian 列；检查输出矩阵同理。配平应将结果代回原始状态导数、输出和边界残差，并检查 `success` 与 `stats`；SO(3) 结果还要检查单位范数或 `RᵀR=I, det(R)=1`。路径顺序检查则逐项对照 `result.*_keys` 与扁平数组切片。

## 改动连带影响与最窄验证

更改规格字段需同步验证器键集与用户手册；更改 size/slice 次序会同时影响初值、约束标签、目标和结果键；改变参数构建路径会改变工作点对应的模型；修改 SO(3) 处理要覆盖固定姿态和自由姿态两种情况；改变状态映射则需检查输出选择、可逆性和变换前后向量场一致性。当前求解器回归集中在 `tests/std/runtime/test_solver_paths.py`，最窄命令是 `just test-python-one tests/std/runtime/test_solver_paths.py`。若同时改示例，再运行 `just test-examples`。

## 相关页面

- [库与求解器概览](04-libs-solvers.md)：配平和线性化所在分区。
- [配平与线性化用户手册](/guide/components/std/06-analysis)：规格字段、常见报错与设计工作流。
- [线性系统工具用户手册](/guide/components/std/05-linear)：将 A/B/C/D 接入控制器分析与设计。
- [core 编译与后端](/guide/components/core/03-compile)：编译目标及运行期模型入口。
