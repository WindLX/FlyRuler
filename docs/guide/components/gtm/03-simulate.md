# 推进与记录

编译产物提供两个求值入口：`discrete_fn` 走完整积分步，`continuous_fn` 只求一次导数与观测。这一章说明两者的签名、观测怎么按路径读回、记录怎么落盘。

## 一步推进

`model.discrete_fn(t, x, xd, u, p)` 返回 `(x, xd, y, effects)`，其中 `y` 是 21 通道观测的平坦向量。模型没有额外离散状态，`model.xd.build()` 仍是必须传入的参数：

<<< @/../models/fr_gtm/examples/simulate.py#03-simulate-1

`model.continuous_fn(t, x, xd, u, p)` 返回同形状的四元组，第一项是状态导数。它适合检查某一点的气流角与载荷，例如在给定风与不确定度下取一次输出：

<<< @/../models/fr_gtm/examples/disturbances.py#03-simulate-1

## 按路径读回输出

`model.y.read(y, by="path")` 把平坦向量还原成路径到数组的字典，默认 32 个路径共 144 个数值；打开地面接触后多出七个路径、共 163 个数值：

| 分组 | 路径与维度 |
| --- | --- |
| 运动 | `Root::pos_ned` 3、`Root::vel_body` 3、`Root::vel_ned` 3、`Root::quat` 4、`Root::omega_body` 3、`Root::euler` 3、`Root::quat_dot_reference` 4 |
| 气流与大气 | `Root::altitude` 1、`Root::alpha` 1、`Root::beta` 1、`Root::V` 1、`Root::VE` 1、`Root::mach` 1、`Root::qbar` 1、`Root::gamma` 1、`Root::uvw` 3、`Root::wind_omega` 3、`Root::reynolds` 1、`Root::coefficients` 6 |
| 载荷 | `Root::nz` 1、`Root::force_aero` 3、`Root::force_engine` 3、`Root::force_gravity` 3、`Root::moment_aero` 3、`Root::moment_engine` 3 |
| 推进 | `Root::effective_throttle` 1 |
| 传感器 | `Root::y` 21、`Root::clean_y` 21、`Root::feedback_y` 17、`Root::clean_feedback_y` 17 |
| 作动 | `Root::surface_position` 3、`Root::actuator_position` 4，其中第四个通道是有效油门 |
| 地面（开启时） | `Root::ground_force_body` 3、`Root::ground_moment_body` 3、`Root::ground_penetrations` 3、`Root::ground_normal_forces` 3、`Root::ground_longitudinal_forces` 3、`Root::ground_lateral_forces` 3、`Root::ground_contact_count` 1 |

`Root::y` 是加了噪声的 21 通道，`Root::clean_y` 是同一布局的真值；`feedback_y` 与 `clean_feedback_y` 是去掉四个指令通道的 17 维因果前缀。

## 记录

`Recorder(model, output_dir)` 收集每一步的状态、导数、观测、输入与参数，`save(name)` 写成 parquet：

<<< @/../models/fr_gtm/examples/simulate.py#03-simulate-2

记录列名按 `类别:完整路径[分量]` 展开，回读用 `fly_ruler_std.runtime.record.Loader`。文件结构与列名规则见[记录与回读](/guide/runtime/recording)。

## 示例与 recipe

`models/fr_gtm/examples/` 下的脚本都有对应 recipe：

| 脚本 | recipe | 内容 |
| --- | --- | --- |
| `models/fr_gtm/examples/inspect_model.py` | `just example-inspect` | 打印产物、缓存与状态/输入/输出路径清单 |
| `models/fr_gtm/examples/simulate.py` | `just example-simulate` | 1000 m 与 100 m/s 起做 100 步并落盘 |
| `models/fr_gtm/examples/disturbances.py` | `just example-disturbances` | 稳态风、Dryden 紊流、不确定度与噪声 |
| `models/fr_gtm/examples/ground_operations.py` | `just example-ground <scenario>` | `takeoff` 与 `touchdown`，支持四种后端 |
| `models/fr_gtm/examples/backend_compare.py` | `just example-backends` | NumPy、CasADi 与可选 JAX 的同点对比 |
| `models/fr_gtm/examples/trim_linearize.py` | `just example-trim` | 部分配平并打印 A、B、C、D 形状 |
| `models/fr_gtm/examples/benchmark_jax_compile.py` | `just benchmark-jax-compile` | 度量 JAX 跟踪、lower 与编译耗时 |
| `models/fr_gtm/examples/fly_stick_gtm.py` | `just example-fly-stick` | 飞行手柄驱动模型并推送 Proto 遥测 |
| `models/fr_gtm/examples/fly_stick_profiles/t16000m.toml` | — | T.16000M 设备映射，供 `--profile` 加载 |

离线脚本由 `just test-examples` 串联执行，手柄脚本的 dry-run 由 `just test-examples-stick` 执行。

## 这一章用到的 API

- [`fly_ruler_core.CompiledModel`](/api/core/runtime/index)：`discrete_fn` 与 `continuous_fn` 的签名
- [`fly_ruler_std.runtime.record.Recorder`](/api/std/runtime/record/index)：记录与落盘
- [`fly_ruler_std.runtime.record.Loader`](/api/std/runtime/record/index)：按列名回读
- [`fly_ruler_core` 输出与变量视图](/api/core/index#variableview)：`model.y.read(y, by="path")` 的路径语义

## 边界与常见坑

| 边界 | 说明 |
| --- | --- |
| `xd` 必须传 | 模型没有离散状态，但 `discrete_fn` 与 `continuous_fn` 的签名要求传入 `model.xd.build()` |
| `p` 可以给默认值 | `model.p.default()` 与 `model.p.build()` 都把参数置零扰动，需要非零扰动时显式覆盖 |
| 观测是平坦向量 | `y` 只在 `model.y.read(y, by="path")` 之后才可按名取用，直接切片的列顺序不保证稳定 |
| 噪声通道是标准化的 | `Root::n` 是标准化噪声，标准差由配置决定，乘 1 不等于物理量纲 |
| 地面输出按配置出现 | `enable_ground=False` 时七个 `ground_*` 路径不存在，读它们会报错 |

## 相关页面

- [初值、输入与参数](/guide/components/gtm/02-state-input)：`x`、`u`、`p` 的构造
- [地面运行、风与扰动](/guide/components/gtm/04-scenarios)：场景化用法
- [记录与回读](/guide/runtime/recording)：列名规则与 `Loader`
- [gtm 实现](/dev/components/gtm/01-architecture)：这些输出在装配层怎么导出
