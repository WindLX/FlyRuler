# fr_gtm

`fr_gtm` 是 FlyRuler 版 Generic Transport Model。模型公式、查表数据、执行机构、风场、不确定性和传感器行为以外部 `gtm_ad` 为数值参考；FlyRuler 侧实现强调拓扑清晰和标准 Block 复用。

## 结构

```text
u ──> actuator ─┬─> aero ─┬─> eom ─┬─> sensor ──> y
                │         │        │       ▲
                └─> engine┘        │       │
d ──> wind subsystem ──────────────┘       n
mass ──────────────────────────────> eom
```

| 模块 | 职责 |
| --- | --- |
| `actuator` | 4 个执行机构状态与位置输出 |
| `wind` | 复用 `WindShear`、`SteadyWind`、`DrydenTurbulence` 组成风场子系统 |
| `mass` | 质量、重量、惯量和惯量逆 |
| `aero` | 大气、空速、气动查表、Kalviste 速率分解、气动力和力矩 |
| `engine` | 双发推力、ram drag 和发动机相关力矩 |
| `eom` | 复用 `RigidBody6DOFQuaternion` 推进刚体状态 |
| `sensor` | 21 维测量、偏置、比例误差和噪声 |
| `ground` | 可选 std 三点式接触，提供轮载、滚阻、侧向摩擦和接触力矩 |

## 顶层接口

| 向量      | 维度 | 说明                                   |
| --------- | ---- | -------------------------------------- |
| `x`       | 25   | 刚体 13 维、执行机构 4 维、Dryden 8 维 |
| `xdot`    | 24   | SO3 姿态使用 3 维切空间导数            |
| `u`       | 4    | 控制输入                               |
| `d`       | 4    | 风场 / Dryden 激励                     |
| `n`       | 21   | 传感器噪声                             |
| `p`       | 33   | 风场参数和模型不确定性                 |
| `y`       | 21   | 完整传感器输出                         |
| `clean_y` | 21   | 无噪声测量输出                         |

所有状态、参数和结果访问都使用完整路径，例如 `Root.eom::vel_body`、`Root.wind.params::wind_speed`。

默认 `ground.enabled=False`，因此冻结 `gtm_ad` 布局和轨迹不包含地面 subsystem。使用 `GTMConfig.default(enable_ground=True)` 时参数维度由 33 增至 34，根输出总维度由 106 增至 125，新增 `Root.ground.params::ground_down`，并导出 `ground_force_body/ground_moment_body`、三轮 penetration/normal/longitudinal/lateral force 和 `ground_contact_count`；状态、离散状态和根输入维度不变。轮位与支柱参数源自 [NASA GTM T2 参数](https://github.com/nasa/GTM_DesignSim/blob/master/gtm_design/config/AC_baseparams_T2.m)，全尺寸和 5.5% 缩比按长度、重量与阻尼比规则缩放。地面支承力同时进入 EOM、specific force 和 GTM `nz`。

`build_ground_initial_state()` 的 `forward_speed_mps` 表示沿 NED North 的跑道水平速度，`sink_rate_mps` 表示正 NED Down 下沉率；构造器会根据静态支承姿态将其转换为 FRD `vel_body`，避免机头上仰时把 body +X 速度错误解释成爬升。

33 维参数由 wind 3 维、Dryden calibration 2 维、mass uncertainty 7 维和 aero coefficient uncertainty 21 维组成。主要完整路径为 `Root.wind.params::wind_speed/wind_direction/turbulence_level`、`Root.wind.dryden::wind_speed_low/scale_length_high`、`Root.mass::weight_unc/inertia_unc` 与 `Root.aero::c_static_unc/c_e_unc/c_a_unc/c_r_unc`；默认 uncertainty 与 turbulence 均为零。

21 维 `clean_y/y` 保持 `gtm_ad` 测量顺序：gamma、alpha、beta、TAS、altitude、Euler(3)、body rates(3)、nz、qbar、actual actuators(4)、commanded actuators(4)。为匹配参考输出，gamma/alpha/beta、Euler、body rates 和舵面通道在测量边界使用 degree；内部 EOM、风向和物理角速度仍使用 radian。`y = bias + scale*clean_y + noise_std*n`，最后五个 reference channels 没有建模传感器误差。

`Root.wind.params::wind_direction` 使用 radians，表示从 NED North 顺时针方向。`SteadyWind` 和 `DrydenTurbulence` 共用这一单位。旧版本将 degree 参数直接连入 radian Dryden 端口；当前的 `wind_low` 冻结场景已针对该单位 bug 修正。

气动空速使用 `body_vel_to_aero_regularized(..., speed_epsilon=1e-3)`，ground speed 与 Dryden 驱动速度使用同量纲的 smooth norm。该正则化只用于让零速和极低速处的 air-data/状态导数保持有限；GTM 的有效气动域仍是固定翼前向飞行，零速结果不代表可信的气动辨识点。正常飞行冻结轨迹维持原数值容差，接触启闭、轮载上限和标准 Dryden 高低空分段仍是明确的非光滑边界。

## 示例与验证

```bash
cd models/fr_gtm
just check
just test
just example-inspect
just example-simulate
just example-disturbances
just example-trim
just example-backends
just -- example-ground --scenario takeoff --backend numpy
just -- example-ground --scenario touchdown --backend native
just setup-stick
just -- example-fly-stick --profile examples/fly_stick_profiles/t16000m.toml
just -- example-active-sidestick --profile examples/fly_stick_profiles/t16000m.toml
```

离线 inspect/simulate/disturbances/trim/backend examples 是单模型、单速率流程，直接使用显式调用或 `for` loop；`simulate` 使用 Recorder，`trim` 使用 std `TrimSolver` / `LinearizationSolver`，所有变量均为完整路径。T16000 与 ActiveSidestick 是输入、动力学、反馈、遥测和记录频率不同的 realtime 系统，因此使用 `run_async_realtime` 与 `LoopTask`；普通手柄例子默认 native，可用 `--backend numpy --no-proto` 调试。两者都提供 `--dry-run` 无硬件 smoke。

`tests/data/gtm_reference.npz` 保存从 `gtm_ad` 生成的冻结基准，覆盖 full/scale、四种 flap/gear 构型以及 nominal、风场、Dryden、不确定性和表格边界。常规测试不依赖外部 `gtm_ad` 路径，只有明确更新基准时才运行 `tests/generate_gtm_backend_reference.py`。轨迹回归同时覆盖 NumPy、CasADi、native 与可选 JAX。

完整 GTM 的 JAX 首次编译使用非默认 `just benchmark-jax-compile` 审计。脚本分别记录生成源码大小/最大行宽、continuous/discrete JAXPR equation、StableHLO size 和 trace/lower/compile 时间，并把机器相关结果写入忽略的 `build/jax_compile_benchmark.json`。artifact cache 与 JAX persistent cache用于恢复持久产物，不应拿来掩盖首次 lowering graph 过大；单轨迹实时执行仍优先 native，JAX 路径面向提前编译的批量 rollout。

## 相关页面

- [Wind](/guide/blocks/wind/)
- [RigidBody6DOFQuaternion](/guide/blocks/physics/rigid-body-6dof)
- [GroundContact](/guide/blocks/physics/ground-contact)
- [飞机模型实践](/guide/aircraft-modeling)
- [Graph 工具](/guide/graph)
- [可微建模约定](/guide/differentiable-modeling)
