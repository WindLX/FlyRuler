# 库与求解器

`libs/` 是表达式层的公共能力，`runtime/trim` 与 `runtime/linearize` 是工作点工具。前者要求 `Signal` 与后端的语义一致，后者要求符号视图与键的顺序一致。

## 工程函数

| 模块 | 内容 | 形态 |
| --- | --- | --- |
| `libs/atmosphere.py` | `atmos76(altitude) -> AtmResult` | 接 `Signal`，返回带字段的结果 |
| `libs/coordinates.py` | `body_to_ned`、`body_vel_to_aero` 等机体/气动/NED/地理转换 | 接 `Signal`，返回 `Signal` |
| `libs/rotation.py` | `Quaternion`、`RotationMatrix`（含 `to_matrix`） | 值对象 + 信号函数 |
| `libs/units.py` | `Length`、`Speed`、`Mass`、`Force`、`Moment`、`Inertia`、`Pressure`、`Temperature`、`Angle` | 有类型的标量、Sequence、原生数组与 Signal 换算 |
| `libs/linear_system/` | `analysis`、`design`、`canonical`、`transform` 四个分区 | 纯数组数值工具 |

两类函数的差别是硬约束：接并返回 `Signal` 的（大气、坐标、姿态）必须只调用 core 的数学命名空间与 Signal 运算；接数组的（线性系统工具）不得出现在声明期。

写工程函数时注意：

- **量纲写进名字或类型**：角度用弧度、速度用 m/s、高度用 m；换算走 `libs.units`，不要在函数内部随手乘常数。
- **不缓存状态**：函数是纯的，同一个输入在同一后端上必须给同一个输出。
- **SO(3) 与坐标系约定要写在 docstring 里**：姿态是 BODY→NED 行优先矩阵、机体系 FRD、导航系 NED。这三条在上层文档里反复出现，实现里也要写清楚。
- **实现分后端不写在库里**：库里只用 `fr.math.*`，lowering 由 core 负责。

## 单位换算的类型与运算层

`libs.units` 保留九个单位类、全部常量和静态方法。每个方法用三个 overload 描述输入输出：Python `int/float → float`、`RealSequence → NumpyArray`，以及相应算术 `Protocol[R] → R`。调用方传入 Signal、JAX 数组或 CasADi 符号时可推断其原生返回类型，不会获得所有后端组成的联合类型。

输入适配与算术协议集中在 core 的 `model/numeric.py`。它只把纯数值 Sequence 物化为规则嵌套列表，验证实数元素后复用 `_NumPyRuntime.to_numpy(..., copy=False)` 转为 `float64` 数组。原生数组和 Signal 不经过这条路径，也不需要导入可选后端。std 不自行判断后端类型，不调用 `np.asarray` 或构造 CasADi/JAX 对象。

`SupportsMultiply[R]`、`SupportsDivide[R]`、`SupportsAdd[R]`、`SupportsSubtract[R]` 只要求与一个浮点常量运算并返回 `R`，不要求返回 `Self`。例如 Python 整数换算后成为浮点数，NumPy 整数数组可以提升为浮点数组。对 NumPy 返回 dtype 的静态精度沿用第三方类型声明，不用强制转换注解伪造更精确的类型。

纯缩放保持源码原来的乘法或除法。温度中的摄氏/开氏是加减偏移；华氏/开氏保留“先减、再乘、最后加”的顺序，类型约束对应 `SupportsSubtract[SupportsMultiply[SupportsAdd[R]]]`，逐步描述中间运算结果，不强迫输入与输出类型相同。

一般单位换算为 $y=ax$；绝对温度为 $y=ax+b$，因此对输入的导数均为 $a$，对应的向量 Jacobian 为 $aI$。温差换算应只有缩放，不得复用包含绝对温度偏移的方法。现有换算因子及标准重力约定保持不变。

修改输入适配时，回归 `tests/std/libs/test_units_contract.py`；它覆盖全部换算方法的标量、Sequence、NumPy、Signal 编译、CasADi `DM/SX/MX` 与 Jacobian，以及 JAX `jit` 和微分。`tests/std/typing/units.py` 纳入既有 std mypy 入口，用 `assert_type` 验证返回关系，并用预期类型错误验证非法输入。

## 配平

`runtime/trim/` 的结构：

| 成员 | 作用 |
| --- | --- |
| `TrimSpec`（`spec.py`，Pydantic 模型） | 目标、边界与求解设置；`_validate_keys_hint` 给出键写错时的提示 |
| `TrimSolver`（`solver.py`） | 构造时检查 CasADi 后端并对齐键；模块级 `_compute_sizes`、`_build_slices`、`_build_z0` 组装维数、切片与初值，`_constraint_vector` / `_bound_vector` 组装约束与边界，`solve(verbose=False)` 求解 |

流程是「按类别（状态/输入/输出/参数）展开 → 未知量拼成优化向量 → 约束与边界按 `z` 的切片段拼 → 交给求解器」。所以键的**顺序与个数**决定所有东西：错一处，切片就错位。

## 线性化

`runtime/linearize/` 与之平行：`LinearizationSpec` 校验映射规则（`_validate_mapping_rules`），`LinearizationSolver` 走 `_validate_casadi_backend` → `_validate_keys` → `_compute_sizes` → `_resolve_keys_and_sizes` → `solve`，内部用 `_build_op_vec`、`_build_param_vec` 造工作点向量，`_slice_symbol` 从符号视图切出各段，`_get_y_sym` 组装输出，`_apply_state_mapping` 处理状态映射（需要时附加状态变换矩阵并把它一起返回）。

两者都要求 **CasADi 模型**：符号求导与约束求解都建立在 `model.sx`/`model.mx` 上。别的后端没有符号视图，会直接被 `_validate_casadi_backend` 拒绝。

## 数值工具的位置

`libs/linear_system/` 里的函数不参与编译，用户在脚本里直接调用：能控性判据、极点与稳定性、Lyapunov/Riccati 求解、极点配置、规范型与连续离散转换。它们是纯 NumPy 语义的数组函数，不需要模型。

## 二次开发注意

- **新增库函数先定约定**：输入是不是 `Signal`、单位、坐标系、返回值结构（`AtmResult` 这类）都要写清楚。
- **求解器改动要保键序**：`_compute_sizes`/`_build_slices` 与 `_validate_keys` 是同一套约定，改一处必须同步另一处，并补「键写错要报错」的测试。
- **不要吞掉求解失败**：`success` 与求解器统计必须原样返回，让使用者能判断。
- **符号与数值一致**：线性化的 `A`、`B`、`C`、`D` 要与数值扰动结果对得上，测试里至少做一次交叉验证。

## 验证

| 命令                                     | 覆盖                             |
| ---------------------------------------- | -------------------------------- |
| `just test-python-one tests/std/libs`    | `libs/` 的测试（含线性系统工具） |
| `just test-python-one tests/std/runtime` | 配平与线性化的测试               |
| `just test-python-one <path>`            | 单个测试文件                     |

## 深入源码

- [物理、坐标与数值约定](10-physics-conventions.md)：Signal 表达式与离线数值函数的区别。
- [配平与线性化的工作点流程](11-working-point-solvers.md)：未知量、约束、切片与状态映射。

## 相关页面

- [运行时](03-runtime.md)：循环与记录
- [配平与线性化（使用者视角）](/guide/components/std/06-analysis)：`TrimSpec` / `LinearizationSpec` 字段
- [线性系统工具（使用者视角）](/guide/components/std/05-linear)：`analysis`/`design`/`canonical`/`transform` 的公开函数
