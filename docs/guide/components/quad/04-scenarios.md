# 地面、风与扰动

四旋翼的主要使用场景都围绕三件事：起点与落点在地面上（四点滑橇接触）、空中有风、参数并不精确。这一章给出这三条的配置方式、可用的诊断输出和一个可以直接跑的扰动对比。

对应示例：`models/fr_quad/examples/free_fall.py`、`models/fr_quad/examples/disturbances.py`。

## 地面接触

地面接触直接用 std 的多点接触块，模型包只提供四点滑橇的默认配置。`config.toml` 的 `[ground]` 节给出平面位置与四个接触点：

```toml
[ground]
enabled = true
ground_down = 0.0
friction_velocity_scale = 0.05

[[ground.contacts]]
name = "front_right"
point_body = [0.074, 0.093, 0.08]
normal_stiffness = 400.0
normal_damping = 25.0
rolling_resistance_coefficient = 0.8
lateral_friction_coefficient = 0.8
max_normal_force = 200.0
```

四个接触点是 `front_right`、`rear_right`、`front_left`、`rear_left`，`point_body` 用机体 FRD 坐标；`ground_down` 是地面在 NED 下方向上的位置。把 `enabled` 设为 `false` 会保留穿透诊断但接触力为零，适合做对照实验。

静止时四点的法向力之和等于重量，这是静态预载；`altitude_agl_m=0` 的初值正落在这个平衡位置。接触打开后，下列输出可以用于诊断：

| 完整路径 | 含义 |
| --- | --- |
| `Root::ground_force_body`、`Root::ground_moment_body` | 合力与合力矩 |
| `Root::ground_penetrations` | 各接触点穿透量 |
| `Root::ground_normal_forces` | 各接触点法向力 |
| `Root::ground_longitudinal_forces`、`Root::ground_lateral_forces` | 纵向与横向摩擦力分量 |
| `Root::ground_contact_count` | 当前接触点数 |

自由落体是最直观的落地场景：把 `initial_rpm` 改成 0，从 10 m 高度无动力下落，观察触地与稳定：

<<< @/../models/fr_quad/examples/free_fall.py#04-scenarios-1

## 风

风通过根输入 `Root::wind_ned` 给出，单位 m/s，方向是世界 NED。风块按姿态把它旋转到机体系，即 `wind_body = dcm.T @ wind_ned`，再与机体系速度合成出气流速度；这两个量都能从输出里读到：

| 完整路径                    | 含义                               |
| --------------------------- | ---------------------------------- |
| `Root::wind_body`           | 旋转到机体系后的风速               |
| `Root::air_velocity_body`   | 相对于气流的机体速度，气动力由它算 |
| `Root::specific_force_body` | 比力，含气动与地面力，不含重力     |

零风时 `Root::air_velocity_body` 就等于机体系速度；风场本身不在模型里，模型只接受这一路外部风输入。

## 扰动场景

`disturbances.py` 对五个场景各算一步，用 `continuous_fn` 比较状态导数的量级与旋翼转速均值：

| 场景         | 电机指令                     | 风                |
| ------------ | ---------------------------- | ----------------- |
| `hover`      | 全零                         | 无                |
| `roll`       | `[0.08, -0.08, -0.08, 0.08]` | 无                |
| `pitch`      | `[0.08, 0.08, -0.08, -0.08]` | 无                |
| `collective` | 四个 `0.08`                  | 无                |
| `north wind` | 全零                         | `[5.0, 0.0, 0.0]` |

指令按右前、左后、左前、右后的顺序给出，因此差分指令表现为滚转或俯仰力矩。跑 `just example-disturbances` 会打印每个场景的最大 `|xdot|` 与转速均值，是检查接线是否按预期工作的快捷手段。

## 不确定度

质量、惯量、推力、阻力与反扭矩都可以在运行期扰动，端口见[初值、输入与参数](/guide/components/quad/02-state-input)。扰动按 `1 + delta` 缩放标称值，`delta` 的绝对值被裁剪到 `UncertaintyConfig.relative_limit`（默认 `0.5`）：

```python
p = model.p.build(
    {
        "Root.mass::mass_unc": np.array([0.1]),
        "Root.aero::thrust_unc": np.array([0.05, 0.05, 0.05, 0.05]),
    }
)
```

参数端口是声明的，写错路径会落在未知键上；用 `model.p.keys` 核对。改这些参数不需要重新编译，也不改变标定表本身。

## 边界与坑

| 现象 | 原因 |
| --- | --- |
| 静止时下沉或反复弹跳 | 接触刚度与阻尼决定穿透深度与恢复，`normal_stiffness`、`normal_damping` 与初值间隙要一起看 |
| 接触开启且 `altitude_agl_m=0` 时仍不静止 | 初始转速非零会额外产生升力，落震试验应把 `motor_rpm` 传 `0.0` |
| 摩擦力方向反了 | 接触点的 `point_body` 用机体 FRD 坐标，纵向与横向系数分别作用于机体 x 与 y |
| 开了风但姿态没变化 | 风只进气流速度，力矩仍由旋翼与气动产生，比较 `Root::air_velocity_body` 与 `Root::specific_force_body` |
| 不确定度拉满后结果发散 | `relative_limit` 默认 `0.5`，是上界而不是建议值，标定表外推只在饱和裁剪范围内有意义 |

## 这一章用到的 API

- [quad 配置](/api/quad/config)：`QuadRotorConfig`、`load_config`、`UncertaintyConfig`
- [quad 风与传感器块](/api/quad/blocks/wind)：`ExternalWind` 与端口
- [std 地面接触](/api/std/blocks/physics/index)：`GroundContact`、`GroundContactConfig`、`GroundContactPointConfig`
- [std 记录与回读](/api/std/runtime/record/index)：把落震与扰动场景落盘再对比
