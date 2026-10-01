# fr_f16

`fr_f16` 是从 `pyf16` 移植的 HIFI F-16 模型。FlyRuler 对外使用 SI 单位、NED/FRD 坐标和 scalar-first SO3 quaternion；NASA/pyf16 气动表仍是数值兼容面，模型内部完成原始表格单位与公开 SI 量之间的转换。

## 模型边界

- 状态包含刚体 13 维、执行机构 4 维、LEF 2 维和 Dryden 8 维；控制为 `[thrust_N, elevator_rad, aileron_rad, rudder_rad]`。
- 根输入为 `u(4)`、Dryden 激励 `d(4)` 和标准化传感器噪声 `n(23)`；默认零输入保持确定性。
- 风场复用 std `WindShear`、`SteadyWind`、`DrydenTurbulence`；`Root.wind.params::wind_direction` 使用 radians。
- 运行时参数覆盖质量/惯量、`[CX,CZ,Cm,CY,Cn,Cl]` 六气动系数与推力相对不确定性；默认为零并按 `relative_limit` 限幅。
- 默认使用 pyf16 的参考大气近似以保持数值兼容；需要标准大气时设置 `F16Config.atmosphere = "atmos76"`。
- 冻结 `pyf16` trajectory 覆盖 NumPy、CasADi、native 与可选 JAX 后端。JAX 需要 `JAX_ENABLE_X64=1`，且未安装时会跳过。
- 默认不实例化地面模型；`F16Config.default(enable_ground=True)` 使用 std 三点式接触和 JSBSim F-16A 轮位，不改变状态或根输入维度。

| 向量   | 维度 | 说明                                        |
| ------ | ---- | ------------------------------------------- |
| `x`    | 27   | 刚体、执行机构、LEF 与 Dryden 状态          |
| `xdot` | 26   | SO3 quaternion 使用 3 维切空间导数          |
| `u`    | 31   | `Root::u(4) + Root::d(4) + Root::n(23)`     |
| `p`    | 19   | 风场 5 维与模型不确定性 14 维               |
| `y`    | 133  | 全部根输出，其中 `Root::y/clean_y` 各 23 维 |

23 维传感器布局固定为 NED position `0:3`、NED velocity `3:6`、Euler `6:9`、gyro `9:12`、specific force `12:15`、alpha/beta/TAS/qbar `15:19`、actual thrust/elevator/aileron/rudder `19:23`。`clean_y` 为真值，`y = clean_y + std*n`；采样、随机种子与相关性由用户 loop 负责。

19 维参数布局由 wind/Dryden 5 维和 uncertainty 14 维组成。使用 `Root.wind.params::wind_speed/wind_direction/turbulence_level`、`Root.wind.dryden::wind_speed_low/scale_length_high`、`Root.mass::mass_unc/inertia_unc(6)`、`Root.aero::coefficient_unc(6)`、`Root.propulsion::thrust_unc` 配置运行时场景；所有 uncertainty 默认零，并在各自物理 Block 内按 `F16UncertaintyConfig.relative_limit` 裁剪。`coefficient_unc` 顺序固定为 `[CX,CZ,Cm,CY,Cn,Cl]`，惯量 uncertainty 顺序为 `[xx,yy,zz,xy,xz,yz]`。

specific force 是 aero 与 propulsion 非重力载荷除以当前不确定质量。稳态风与 Dryden 只通过 air-relative velocity/rate 改变气动；sensor noise 只改变 `y`，不会改变 `clean_y` 或 plant trajectory。默认 `atmosphere="pyf16"` 保持冻结参考，`"atmos76"` 是明确的替代物理配置，不应与 pyf16 reference 混为同一数值合同。

启用地面 subsystem 后参数维度由 19 增至 20，根输出总维度由 133 增至 152，新增 `Root.ground.params::ground_down`，并导出 `ground_force_body/ground_moment_body`、三轮 penetration/normal/longitudinal/lateral force 和 `ground_contact_count`。轮位与支柱参数来自 [JSBSim F-16A 模型](https://github.com/JSBSim-Team/jsbsim/blob/master/aircraft/f16/f16.xml)，在配置边界从 construction frame/inch 转换为相对质心的 FRD/SI。地面支承力进入 EOM 与 specific force，离地后所有接触载荷归零。`build_ground_initial_state()` 默认求静态支承，也可用 `altitude_agl_m`、`sink_rate_mps` 和 `forward_speed_mps` 构造 touchdown 初值。

`forward_speed_mps` 表示沿 NED North 的跑道水平速度，`sink_rate_mps` 表示正 NED Down 下沉率；构造器会根据静态支承姿态将其转换为 FRD `vel_body`，因此起飞滑跑不会因为机体 pitch 而自带非零垂向速度。

气动空速、攻角和侧滑角使用 `body_vel_to_aero_regularized(..., speed_epsilon=1e-3)`，Dryden 驱动速度使用 smooth norm。这样可避免零速处将 `sqrt` 或除法的无效导数送入 CasADi/JAX，但不扩大 HIFI 气动表或 pyf16 大气近似的可信域：配平、线性化和梯度优化仍应位于固定翼前向飞行包线以及正温度、正密度、正静压区域内。模型不再在静压趋零时静默替换海平面值；越出有效域应作为非法 operating point 报告。接触启闭、执行机构限位、LEF 分段与气动表边界保持原模型的精确非光滑语义。

## 示例与联调

```bash
cd models/fr_f16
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
```

离线 inspect/simulate/disturbances/trim/backend examples 是单模型、单速率流程，直接使用显式调用或 `for` loop；`simulate` 使用 Recorder，trim/linearize 使用完整路径。`example-fly-stick` 包含不同频率的输入、动力学、proto、记录和状态任务，因此使用 std `run_async_realtime`；默认通过 CasADi + native codegen 运行，可用 `--backend numpy --no-proto` 或 `--backend casadi --no-proto` 调试，并支持 `--dry-run` 无硬件 smoke。手柄和 proto 是可选集成，不属于普通模型安装的必需依赖。

## 参考更新

常规 trajectory 测试使用包内冻结 `.npz`，不需要外部 checkout。仅在明确更新参考时设置 `PYF16_PATH` 并运行 `tests/generate_pyf16_backend_reference.py`。

## 相关页面

- [建模约定](/guide/conventions)
- [飞机模型实践](/guide/aircraft-modeling)
- [RigidBody6DOFQuaternion](/guide/blocks/physics/rigid-body-6dof)
- [GroundContact](/guide/blocks/physics/ground-contact)
- [Stick 工具](/guide/stick)
- [Proto Runtime API](/api/proto-api)
- [可微建模约定](/guide/differentiable-modeling)
