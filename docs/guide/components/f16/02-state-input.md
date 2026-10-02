# 初值、输入与参数

编译好的模型是一个纯函数：给它状态、离散状态、输入与参数，它返回下一步。这一章说明 27 元状态怎么给、三组输入怎么拼、19 个运行时参数怎么改。

## 最小可运行

```python
x = build_initial_state(model, cfg)
xd = model.xd.build()
u = build_input(model, cfg.initial.control)
p = model.p.default()
```

`build_initial_state` 按完整路径逐项填入配置里的初值，`build_input` 把控制、Dryden 白噪声与传感器噪声拼成 `u/d/n` 三段。完整脚本见 `models/fr_f16/examples/simulate.py`。

## 27 元状态

默认连续状态是 27 元、13 条路径。刚体、作动器、前缘襟翼与 Dryden 成形滤波器各占一部分，其中侧向与垂向阵风的滤波器是二阶，因此维度为 2：

| 路径 | 维度 | 单位 | 默认值 |
| --- | --- | --- | --- |
| `Root.eom::pos_ned` | 3 | m | `[0, 0, -10000 ft]`，即约 3048 m 高度 |
| `Root.eom::vel_body` | 3 | m/s | `[500 fps, 0, 0]`，即约 152.4 m/s 前飞 |
| `Root.eom::quat` | 4 | — | 由 `F16InitialCondition.euler` 换算的标量在前四元数 |
| `Root.eom::omega_body` | 3 | rad/s | 零 |
| `Root.actuator::position` | 4 | N, rad | `[1000 lbf, 0, 0, 0]`，即约 4448 N 推力与零舵偏 |
| `Root.lef::lef` | 1 | rad | 按 `initial_lef` 由高度、空速与迎角算出 |
| `Root.lef::feedback_state` | 1 | deg | `-degrees(alpha)` |
| `Root.wind.dryden::u_gw` | 1 | — | 零 |
| `Root.wind.dryden::v_gw` | 2 | — | 零 |
| `Root.wind.dryden::w_gw` | 2 | — | 零 |
| `Root.wind.dryden::p_gw` | 1 | — | 零 |
| `Root.wind.dryden::q_gw` | 1 | — | 零 |
| `Root.wind.dryden::r_gw` | 1 | — | 零 |

用 `model.x.keys` 打印实际路径，用 `model.x.info(path)` 查单位与所属信号。

## 三组输入

`build_input(model, command=None, *, dryden_noise=None, sensor_noise=None)` 组装 `model.u` 布局：

| 路径 | 维度 | 内容 |
| --- | --- | --- |
| `Root::u` | 4 | `[thrust_N, elevator_rad, aileron_rad, rudder_rad]`，缺省取 `cfg.initial.control` |
| `Root::d` | 4 | Dryden 白噪声 `[nu, nv, nw, np]`，缺省为零 |
| `Root::n` | 23 | 标准化传感器噪声，顺序与 `F16SensorNoiseConfig.flat_std()` 一致，缺省为零 |

扰动样本由调用方显式给出，模型内部不生成随机数：

```python
u_gust = build_input(
    model,
    cfg.initial.control,
    dryden_noise=[0.4, -0.2, 0.3, -0.1],
    sensor_noise=[0.0] * 23,
)
```

## 运行时参数

`model.p` 暴露 9 条路径、19 个数值，都用相对增量表示，全部裁剪在 `F16UncertaintyConfig.relative_limit` 之内（默认 0.5）：

| 路径 | 维度 | 单位 | 作用 |
| --- | --- | --- | --- |
| `Root.aero::coefficient_unc` | 6 | — | 系数相对偏差，顺序 `[CX, CZ, Cm, CY, Cn, Cl]` |
| `Root.mass::mass_unc` | 1 | — | 质量相对偏差 |
| `Root.mass::inertia_unc` | 6 | — | 惯量相对偏差，顺序 `[xx, yy, zz, xy, xz, yz]` |
| `Root.propulsion::thrust_unc` | 1 | — | 推力相对偏差 |
| `Root.wind.params::wind_speed` | 1 | m/s | 稳态风速 |
| `Root.wind.params::wind_direction` | 1 | rad | 平均风向 |
| `Root.wind.params::turbulence_level` | 1 | — | 紊流强度，兼作 Dryden 门控 |
| `Root.wind.dryden::wind_speed_low` | 1 | m/s | Dryden 低频风速 |
| `Root.wind.dryden::scale_length_high` | 1 | m | Dryden 高频尺度长度 |

改动方式是按路径读写再写回布局：

```python
import numpy as np

parameters = model.p.read(p, by="path")
parameters["Root.wind.params::wind_speed"] = np.array([12.0])
parameters["Root.wind.params::wind_direction"] = np.array([np.deg2rad(35.0)])
p_windy = model.p.build(parameters)
```

## 边界与常见坑

| 情况 | 说明 |
| --- | --- |
| 直接改数组 | `p` 是扁平的默认向量，按路径覆盖后要用 `model.p.build` 写回，编译器才能按布局解释 |
| 路径写法 | 参数与控制都用完整路径，`Root.wind.params::` 前缀不能省；路径写错时 `read`/`build` 会直接报错 |
| 单位 | 控制里的舵面是弧度、推力是牛顿；`control_actual_deg` 这类输出才用度 |
| 欧拉角与四元数 | `F16InitialCondition.euler` 便于人工编辑，编译后的状态存 `quat`，两者不要混用 |
| 概率分布 | `Root::d` 与 `Root::n` 是标准化样本，采样方式、零偏与相关性由调用方负责 |
| 不确定度上界 | `relative_limit` 默认 0.5，写成更大的值不会放宽裁剪，块内仍按配置上界截断 |

## 这一章用到的 API

- [`build_initial_state`、`build_input`、`build_ground_initial_state`](/api/f16/system)：状态与输入构造
- [`F16InitialCondition`、`F16UncertaintyConfig`、`F16SensorNoiseConfig`](/api/f16/config)：初值与扰动配置
- [`model.x`、`model.u`、`model.p`](/api/core/runtime/index)：变量视图与读写

## 相关页面

- [组装与编译](/guide/components/f16/01-build)：配置与后端
- [推进与记录](/guide/components/f16/03-simulate)：用这些量推进
- [地面、风与扰动](/guide/components/f16/04-scenarios)：把这些输入组合成场景
