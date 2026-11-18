# 地面、风与扰动

四种场景各自对应一组输入：跑道上的地面接触、稳态风与 Dryden 紊流、传感器噪声、以及参数不确定度。这一章给出配置入口、初始状态与叠加方式。

## 地面接触

地面是可选能力，打开后系统里才挂 `GroundContact`：

```python
cfg = F16Config.default(enable_ground=True)
builder = F16System.build("Root", cfg)
```

接触几何来自 JSBSim 的 F-16A 机轮与支柱数据，前轮与左右主轮共三个接触点。静支撑载荷由全机重量与接触点几何反解，`max_normal_force` 取该载荷的十倍；滚动阻力系数 0.02，侧向摩擦系数 0.5。跑道高度由 `F16WindConfig.runway_altitude` 描述风切变参考；实际接触平面由 `cfg.ground.ground_down` 描述。

跑道相对初值由 `build_ground_initial_state` 构造：

```python
x = build_ground_initial_state(model, cfg, forward_speed_mps=20.0)
x_touchdown = build_ground_initial_state(
    model, cfg, forward_speed_mps=70.0, altitude_agl_m=1.0, sink_rate_mps=1.5
)
```

三个标量必须有限且非负，否则抛 `ValueError`。姿态由 `solve_static_ground_pose` 解出，`altitude_agl_m` 从静支撑下压量里扣除；速度先按 NED 写成 `[forward_speed_mps, 0, sink_rate_mps]`，再旋转到机体系，因此带俯仰的接地姿态不会产生额外的爬升或下沉。

`models/fr_f16/examples/ground_operations.py` 给出两个完整场景：起飞滑跑用 20 m/s 初速与最大推力指令，速度到 70 m/s 后给 -0.12 rad 的升降舵；接地用 70 m/s、离地 1 m、下沉率 1.5 m/s 与最小推力。结果写入 `results/f16_ground/`，并打印末态高度与轮载荷。

## 风与紊流

风参数既能编译期设定，也能运行时改写。稳态风经过风切变修正后进入气动通道；Dryden 紊流由四个白噪声通道驱动，受 `turbulence_level` 门控：

```python
parameters = model.p.read(nominal_p, by="path")
parameters["Root.wind.params::wind_speed"] = np.array([12.0])
parameters["Root.wind.params::wind_direction"] = np.array([np.deg2rad(35.0)])
parameters["Root.wind.params::turbulence_level"] = np.array([3.0])
dryden_p = model.p.build(parameters)

dryden_u = build_input(
    model, initial.control, dryden_noise=np.array([0.4, -0.2, 0.3, -0.1])
)
```

`turbulence_level` 大于 `1e-3` 时白噪声透传，否则系统送零，effects 中 `Root.wind::gust` 与 `Root.wind::omega` 也随之归零。Dryden 的空速取机体系速度模长，因此风子系统不会通过气动通道形成代数反馈环。

| 字段                | 默认值   | 说明                 |
| ------------------- | -------- | -------------------- |
| `runway_altitude`   | 0.0 m    | 风切变的跑道参考高度 |
| `wind_speed`        | 0.0 m/s  | 稳态风速             |
| `wind_direction`    | 0.0 rad  | 平均风向             |
| `turbulence_level`  | 0.0      | 紊流强度，取值 0~7   |
| `wind_speed_low`    | 15.0 m/s | Dryden 低频风速      |
| `scale_length_high` | 533.4 m  | Dryden 高频尺度长度  |

## 传感器噪声

`Root::n` 是 23 元标准化样本，模型计算 `measurement = truth + std * sample`，内部不生成随机数。通道顺序与默认尺度：

| 通道 | 个数 | 默认标准差 |
| --- | --- | --- |
| NED 位置 | 3 | `[0.05, 0.05, 0.10]` m |
| NED 速度 | 3 | 0.02 m/s |
| 欧拉角 | 3 | 0.002 rad |
| 陀螺 | 3 | 0.001 rad/s |
| 比力 | 3 | 0.02 m/s² |
| 迎角、侧滑角 | 2 | 0.125° |
| 真空速 | 1 | 0.5 m/s |
| 动压 | 1 | 0.00028 psi |
| 控制量 `[thrust_N, elevator_rad, aileron_rad, rudder_rad]` | 4 | 推力为 0，三个舵面为 0.01° |

```python
sensor_u = build_input(
    model, initial.control, sensor_noise=np.linspace(-1.0, 1.0, 23)
)
```

## 参数不确定度

四个不确定度参数都用相对增量缩放标称量，并在块内裁剪到 局部配置的 `relative_limit`（默认 0.5）：`mass_unc`、`inertia_unc`、`coefficient_unc` 与 `thrust_unc`。惯量的镜像分量共享同一扰动，因此 FRD 惯量张量保持对称。

```python
parameters = model.p.read(nominal_p, by="path")
parameters["Root.mass::mass_unc"] = np.array([0.10])
parameters["Root.mass::inertia_unc"] = np.array([0.10, 0.0, 0.0, 0.0, 0.0, 0.0])
parameters["Root.aero::coefficient_unc"] = np.array([0.10, 0.0, 0.0, 0.0, 0.0, 0.0])
parameters["Root.propulsion::thrust_unc"] = np.array([0.10])
uncertain_p = model.p.build(parameters)
```

`models/fr_f16/examples/disturbances.py` 把标称、稳态风、Dryden、传感器噪声与不确定度五个情形放在同一初值下，用一次 `continuous_fn` 求值比较 TAS、马赫数、风、质量、推力与噪声范数。

## 边界与常见坑

| 情况 | 说明 |
| --- | --- |
| 没打开地面就取地面输出 | 七条 `Root::ground_*` effects 只在 `enable_ground=True` 的配置里存在 |
| 地面初值为负 | 三个标量参数都会校验，非有限或负值直接抛 `ValueError` |
| 风没有效果 | `wind_speed` 与 `turbulence_level` 都是零，或紊流强度没超过 `1e-3` 的门控 |
| 风向单位 | `wind_direction` 是弧度；示例里用 `np.deg2rad` 从度数换算 |
| 噪声量级 | `Root::n` 是标准化样本，实际幅度由 `F16SensorNoiseConfig` 的标准差决定 |
| 不确定度被裁剪 | 输入超过 `relative_limit` 会被截断，写更大的值不会放大扰动 |

## 这一章用到的 API

- [`build_ground_initial_state`](/api/f16/init)：跑道相对初值
- [局部物理配置](/api/f16/components/index)：风、传感器与载荷扰动
- [`GroundContact`、`GroundContactPoint`](/api/std/blocks/physics/index)：地面接触块
- [`DrydenTurbulence`、`SteadyWind`、`WindShear`](/api/std/blocks/wind/index)：风与紊流块

## 相关页面

- [初值、输入与参数](/guide/components/f16/02-state-input)：参数路径与单位
- [配平、线性化与后端对比](/guide/components/f16/05-analysis)：在扰动配置下重新配平
- [f16 实现](/dev/components/f16/01-architecture)：地面与风的接线方式
