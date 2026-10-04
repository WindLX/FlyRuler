# 库与求解器

`libs/` 是表达式层的公共能力，`runtime/trim` 与 `runtime/linearize` 是工作点工具。前者要求 `Signal` 与后端的语义一致，后者要求符号视图与键的顺序一致。

## 工程函数

| 模块 | 内容 | 形态 |
| --- | --- | --- |
| `libs/atmosphere.py` | `atmos76(altitude) -> AtmResult` | 接 `Signal`，返回带字段的结果 |
| `libs/coordinates.py` | `body_to_ned`、`body_vel_to_aero` 等机体/气动/NED/地理转换 | 接 `Signal`，返回 `Signal` |
| `libs/rotation.py` | `Quaternion`、`RotationMatrix`（含 `to_matrix`） | 值对象 + 信号函数 |
| `libs/units.py` | `Length`、`Speed`、`Mass`、`Force`、`Moment`、`Inertia`、`Pressure`、`Temperature`、`Angle` | 常量换算 |
| `libs/linear_system/` | `analysis`、`design`、`canonical`、`transform` 四个分区 | 纯数组数值工具 |

两类函数的差别是硬约束：接并返回 `Signal` 的（大气、坐标、姿态）必须只调用 core 的数学命名空间与 Signal 运算；接数组的（线性系统工具）不得出现在声明期。

写工程函数时注意：

- **量纲写进名字或类型**：角度用弧度、速度用 m/s、高度用 m；换算走 `libs.units`，不要在函数内部随手乘常数。
- **不缓存状态**：函数是纯的，同一个输入在同一后端上必须给同一个输出。
- **SO(3) 与坐标系约定要写在 docstring 里**：姿态是 BODY→NED 行优先矩阵、机体系 FRD、导航系 NED。这三条在上层文档里反复出现，实现里也要写清楚。
- **实现分后端不写在库里**：库里只用 `fr.math.*`，lowering 由 core 负责。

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
