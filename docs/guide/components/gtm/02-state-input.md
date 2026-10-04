# 初值、输入与参数

GTM 的状态是 26 元平坦向量，输入是三个舵面、油门指令与三路随机源，运行时参数分风与不确定度两组。这一章说明两种初值构造函数、完整路径构造方式，以及每个输入与参数的维度、单位与顺序。

## 两种初值

`build_initial_state(model, cfg, *, throttle=0.0)` 给出平飞默认状态：位置在 NED 原点，机体系速度 50 m/s 向前，四元数为标量在前的单位四元数，角速度、三个舵面位置与八个 Dryden 状态全为零，发动机的两个滞后状态取 `throttle` 对应的配平值。

`build_ground_initial_state(model, cfg, *, forward_speed_mps=0.0, altitude_agl_m=0.0, sink_rate_mps=0.0)` 给出跑道相对状态：姿态由 `solve_static_ground_pose(cfg.ground, cfg.aircraft.w0)` 解出静态停机姿态，再按 `altitude_agl_m` 降低高度；水平速度与下降率在写入前旋转到机体系，因此带俯仰的停机姿态不会额外引入爬升或下降率。三个关键字参数都必须是有限非负值，否则抛 `ValueError`。它需要配置里打开地面接触。

起飞滑跑与接地各自的初值取值：

<<< @/../models/fr_gtm/examples/ground_operations.py#02-state-input-1

## 直接构造状态

需要精确指定某个状态分量时用完整路径构造：

<<< @/../models/fr_gtm/examples/simulate.py#02-state-input-1

状态路径与维度：

| 路径                      | 维度   | 说明                                 |
| ------------------------- | ------ | ------------------------------------ |
| `Root.eom::pos_ned`       | `(3,)` | NED 位置，高度取 `-pos_ned[2]`       |
| `Root.eom::vel_body`      | `(3,)` | 机体系速度                           |
| `Root.eom::quat`          | `(4,)` | scalar-first 四元数，声明为 SO3 状态 |
| `Root.eom::omega_body`    | `(3,)` | 机体系角速度                         |
| `Root.actuator::position` | `(3,)` | 升降舵、副翼与方向舵位置，单位度     |
| `Root.engine::lag_state`  | `(2,)` | 发动机二阶滞后的两个内部状态         |
| `Root.wind.dryden::u_gw`  | `(1,)` | 纵向 Dryden 成形滤波器状态           |
| `Root.wind.dryden::v_gw`  | `(2,)` | 横向 Dryden 状态                     |
| `Root.wind.dryden::w_gw`  | `(2,)` | 垂向 Dryden 状态                     |
| `Root.wind.dryden::p_gw`  | `(1,)` | 滚转 Dryden 状态                     |
| `Root.wind.dryden::q_gw`  | `(1,)` | 俯仰 Dryden 状态                     |
| `Root.wind.dryden::r_gw`  | `(1,)` | 偏航 Dryden 状态                     |

## 输入

| 路径 | 维度 | 说明 |
| --- | --- | --- |
| `Root::u` | `(4,)` | `[升降舵_deg, 副翼_deg, 方向舵_deg, 油门指令_percent]`；油门指令先按 `[0,100]` 钳位，再经二阶滞后成为有效油门 |
| `Root::d` | `(4,)` | 四路 Dryden 白噪声 `[nu, nv, nw, np]` |
| `Root::n` | `(21,)` | 标准化传感器噪声，前 17 路进入 17 个物理反馈量 |

`Root::u[3]` 是油门指令，`Root::effective_throttle` 是二阶滞后的等效输出。只有指令裁切到 `[0,100]%`；有效油门不裁切，阶跃开始时可能短暂低于 0%。它直接进入发动机静态映射，最终推力再裁切到非负。

所有随机量都从外部输入进入系统，因此全零输入下模型是确定性的：给定同一初值、输入与参数，四个后端给出相同结果。

## 运行时参数

参数共 11 个路径、33 个数值，用 `model.p.build({...})` 按路径覆盖，覆盖只需写要改的端口：

| 路径 | 维度 | 单位 | 说明 |
| --- | --- | --- | --- |
| `Root.wind.params::wind_speed` | `(1,)` | m/s | 稳态风大小 |
| `Root.wind.params::wind_direction` | `(1,)` | rad | 从 NED 北向顺时针度量的风向 |
| `Root.wind.params::turbulence_level` | `(1,)` | — | 紊流强度，超过 `1e-3` 才开启激励与输出 |
| `Root.wind.dryden::wind_speed_low` | `(1,)` | m/s | 低空风速 |
| `Root.wind.dryden::scale_length_high` | `(1,)` | m | 高空尺度长度 |
| `Root.mass::weight_unc` | `(1,)` | — | 重量相对不确定度 |
| `Root.mass::inertia_unc` | `(6,)` | — | 惯量相对不确定度 `[Ixx, Iyy, Izz, Ixz, Iyz, Ixy]` |
| `Root.aero::c_static_unc` | `(6,)` | — | 静态系数相对不确定度 |
| `Root.aero::c_e_unc` | `(3,)` | — | 升降舵系数相对不确定度 |
| `Root.aero::c_a_unc` | `(6,)` | — | 副翼系数相对不确定度 |
| `Root.aero::c_r_unc` | `(6,)` | — | 方向舵系数相对不确定度 |

风、惯量与气动不确定度一起给：

<<< @/../models/fr_gtm/examples/disturbances.py#02-state-input-1

惯量的六个分量顺序是 `[Ixx, Iyy, Izz, Ixz, Iyz, Ixy]`，与外部参考数据一致；不确定度都按相对量给出，零扰动复现标称参考数据。

## 这一章用到的 API

- [`fr_gtm.build_initial_state`](/api/gtm/system)：平飞默认 26 元状态，`throttle` 关键字给出滞后配平初值
- [`fr_gtm.build_ground_initial_state`](/api/gtm/system)：跑道相对初值
- [`fr_gtm.GTMConfig`](/api/gtm/config)：`ground` 与 `aircraft` 段提供静态地面姿态解算所需参数
- [`fly_ruler_std.runtime.trim.TrimSpec`](/api/std/runtime/trim/index)：需要把这些路径写进配平规格时参考

## 边界与常见坑

| 边界 | 说明 |
| --- | --- |
| 状态是平坦向量 | `Root.eom::quat` 是 4 维 SO3 块，`pos_ned` 从索引 0 开始，位置与单位由 `model.x.info` 给出 |
| 高度是 `-pos_ned[2]` | NED 向下为正，写高度要取负 |
| 风向单位是弧度 | 公开参数用弧度，冻结参考轨迹里存的是度 |
| 惯量顺序固定 | `inertia_unc` 是 `[Ixx, Iyy, Izz, Ixz, Iyz, Ixy]`，与对角分量的直觉顺序不同 |
| 路径写错直接报错 | `model.x.build`、`model.u.build`、`model.p.build` 收到未知路径时抛错，先用 `model.x.keys` 与 `model.p.keys` 打印实际清单 |
| 地面初值需要开地面 | `build_ground_initial_state` 依赖 `cfg.ground`，配置里没开地面接触时先传 `enable_ground=True` |
| 滞后状态要用配平初值 | `Root.engine::lag_state` 零初始对应 0% 有效油门；指定油门时要写 `cfg.engine.lag.trim_state(throttle)`，否则仿真起点会出现一段人为推力爬升 |

## 相关页面

- [组装与配置](/guide/components/gtm/01-build)：`cfg.ground` 从哪儿来
- [推进与记录](/guide/components/gtm/03-simulate)：这些初值与参数怎么进入一步推进
- [地面运行、风与扰动](/guide/components/gtm/04-scenarios)：参数在场景里的实际取法
- [gtm 实现](/dev/components/gtm/02-aero-data)：气动表与参数化契约
