# Block 总览

FlyRuler 标准库提供 18 个 Block，分为 6 大类。每个 Block 有独立的配置、端口和数学模型页面。

## 速查表

### Physics（物理）

| $\mathrm{Block}$                                          | 状态数                                                              | 输入                    | 输出                                                            | 用途                   |
| --------------------------------------------------------- | ------------------------------------------------------------------- | ----------------------- | --------------------------------------------------------------- | ---------------------- |
| [RigidBody6DOF](/guide/blocks/physics/rigid-body-6dof)    | $\mathrm{13 (pos} / \mathrm{vel} / \mathrm{quat} / \mathrm{omega)}$ | force_body, moment_body | pos_ned, vel_body, quat, euler_angles, DCM, LLA, 航迹角等 12 项 | 六自由度刚体动力学     |
| [ConstantGravity](/guide/blocks/physics/constant-gravity) | 0                                                                   | 无                      | g_ned (3,)                                                      | 常值重力向量 [0, 0, g] |
| [WGS84Gravity](/guide/blocks/physics/wgs84-gravity)       | 0                                                                   | LLA (3,)                | g_ned (3,)                                                      | WGS84 椭球重力模型     |

### Wind（风场）

| $\mathrm{Block}$                                         | 状态数 | 输入                                                  | 输出                     | 用途                   |
| -------------------------------------------------------- | ------ | ----------------------------------------------------- | ------------------------ | ---------------------- |
| [SteadyWind](/guide/blocks/wind/steady-wind)             | 0      | quat, wind_speed, wind_direction, [wind_shear_factor] | steady_wind (3,)         | NED→BODY 稳态风向量    |
| [WindShear](/guide/blocks/wind/wind-shear)               | 0      | $\mathrm{altitude}$                                   | wind_shear_factor (1,)   | MIL-F-8785C 风切变系数 |
| [DrydenTurbulence](/guide/blocks/wind/dryden-turbulence) | 有     | wind_speed, altitude, etc.                            | turbulence_velocity (3,) | Dryden 随机湍流        |

### Continuous Systems（连续系统）

| $\mathrm{Block}$                                                       | 状态数       | 输入              | 输出       | 用途                                        |
| ---------------------------------------------------------------------- | ------------ | ----------------- | ---------- | ------------------------------------------- |
| [StateSpace](/guide/blocks/continuous-systems/state-space)             | xdim         | u (udim,)         | y (ydim,)  | 标准线性状态空间 $\dot{x}=Ax+Bu$, $y=Cx+Du$ |
| [TransferFunction](/guide/blocks/continuous-systems/transfer-function) | n (den阶次)  | $\mathrm{u (1,)}$ | y (1,)     | SISO 传递函数 → 可控规范型                  |
| [Integrator](/guide/blocks/continuous-systems/integrator)              | xdim         | xdot (xdim,)      | 无         | 带限幅的纯积分器                            |
| [Derivative](/guide/blocks/continuous-systems/derivative)              | xdim         | u (xdim,)         | dy (xdim,) | 一阶高通滤波微分                            |
| [ZeroPole](/guide/blocks/continuous-systems/zero-pole)                 | n (极点个数) | $\mathrm{u (1,)}$ | y (1,)     | 零极点 → 可控规范型                         |

### Actuators（执行器）

| $\mathrm{Block}$                                          | 状态数          | 输入                                          | 输出                        | 用途                       |
| --------------------------------------------------------- | --------------- | --------------------------------------------- | --------------------------- | -------------------------- |
| [SimpleActuator](/guide/blocks/actuators/simple-actuator) | $\mathrm{adim}$ | command (adim,), [rate_limit, position_limit] | $\mathrm{position (adim,)}$ | 一阶执行器 + 速率/位移限幅 |

### Connections（连接）

| $\mathrm{Block}$                               | 状态数 | 输入                 | 输出                   | 用途           |
| ---------------------------------------------- | ------ | -------------------- | ---------------------- | -------------- |
| [Mux](/guide/blocks/connections/mux)           | 0      | in0, in1, ... (N 个) | out (sum,)             | 多信号拼接     |
| [Demux](/guide/blocks/connections/demux)       | 0      | in (sum,)            | out0, out1, ... (N 个) | 信号按索引拆分 |
| [Selector](/guide/blocks/connections/selector) | 0      | in (input_size,)     | out (output_size,)     | 按索引选择子集 |

### Discrete Systems（离散系统）

| $\mathrm{Block}$                                | 状态数         | 输入     | 输出     | 用途         |
| ----------------------------------------------- | -------------- | -------- | -------- | ------------ |
| [Delay](/guide/blocks/discrete-systems/delay)   | 1 (移位寄存器) | u (dim,) | y (dim,) | z⁻ᴺ 多步延迟 |
| [Memory](/guide/blocks/discrete-systems/memory) | 1 (保持寄存器) | u (dim,) | y (dim,) | 单步状态保持 |

## 参数默认值

所有标准 Block 的 `declare_param()` 都声明了安全默认值。`model.build_p({})` 会自动填充缺失参数：

- 物理常量 → 常见工程默认值（如 `g0=9.80665`）
- 矩阵模型 → 静止中性系统（`A/B/D=0`，`C` 为矩形单位阵）
- 限幅类 → 较大有限边界（`±1.0e12`），避免默认夹零
- 除法分母 → 非零默认值（质量、惯量、时间常数等）

默认值仅供快速原型和结构检查使用。真实模型中应显式覆盖物理参数。

## Block 的典型组合

| 任务               | 组合                                                |
| ------------------ | --------------------------------------------------- |
| 六自由度飞行动力学 | RigidBody6DOF + WGS84Gravity + SteadyWind           |
| 控制律验证         | StateSpace + SimpleActuator + Recorder              |
| 风场扰动注入       | SteadyWind + WindShear + DrydenTurbulence           |
| 信号路由           | $\mathrm{Mux} / \mathrm{Demux} / \mathrm{Selector}$ |
| 滤波与观测         | TransferFunction / ZeroPole / Derivative            |
