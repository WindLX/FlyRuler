# DrydenTurbulence

## Purpose

实现基于 `MIL-F-8785C` 的 Dryden 随机湍流模型，为飞行器动力学模型提供阵风速度与角速率扰动。

## Description

`DrydenTurbulence` 是一个非直接馈通 Block。它接受白噪声驱动、空速、高度、风向、湍流强度和姿态四元数，内部维护 8 个连续状态，分别对应 `u/v/w` 阵风滤波器和 `p/q/r` 角速率滤波器。源码实现对低空和高空参数区进行分段处理，并在 `1000 ft` 至 `2000 ft` 之间线性插值过渡。

## Ports

### Inputs

| 名称 | 维度 | 单位 | 说明 |
| --- | --- | --- | --- |
| `noise` | `(4,)` | `dimensionless` | 带限白噪声 `[nu, nv, nw, np]` |
| `airspeed` | `(1,)` | `m/s` | 真空速 |
| `altitude` | `(1,)` | `m` | 高度 |
| `wind_dir` | `(1,)` | `rad` | 风向 |
| `turb_prob` | `(1,)` | `dimensionless` | 湍流等级/强度索引 |
| `quat` | `(4,)` | `dimensionless` | Body 到 Earth 的四元数 |

### Outputs

| 名称 | 维度 | 单位 | 说明 |
| --- | --- | --- | --- |
| `gust_vel_body` | `(3,)` | `m/s` | 机体系阵风速度 `[u, v, w]` |
| `gust_omega_body` | `(3,)` | `rad/s` | 机体系阵风角速度 `[p, q, r]` |

## States

| 名称 | 维度 | 说明 |
| --- | --- | --- |
| `u_gw` | `(1,)` | 纵向阵风滤波器状态 |
| `v_gw` | `(2,)` | 横向阵风滤波器状态 |
| `w_gw` | `(2,)` | 垂向阵风滤波器状态 |
| `p_gw` | `(1,)` | 滚转阵风滤波器状态 |
| `q_gw` | `(1,)` | 俯仰阵风滤波器状态 |
| `r_gw` | `(1,)` | 偏航阵风滤波器状态 |

## Parameters

| 名称 | 维度 | 单位 | 说明 |
| --- | --- | --- | --- |
| `wind_speed_low` | `(1,)` | `m/s` | 低空风速基准 |
| `scale_length_high` | `(1,)` | `m` | 高空尺度长度 |
| `wing_span` | `(1,)` | `m` | 翼展 |

## Configuration

无配置字段。

## Mathematical Model / Governing Equations

源码实现将模型分为三部分：

1. 低空参数段  
   使用 `altitude` 与 `wind_speed_low` 计算 `L_ug`、`L_vg`、`L_wg` 及 `sigma_ug`、`sigma_vg`、`sigma_wg`。

2. 高空参数段  
   使用高度和 `turb_prob` 在内置表格上插值得到 `sigma`，尺度长度取 `scale_length_high`。

3. 输出插值  
   在 `1000 ft` 与 `2000 ft` 之间构造插值因子 `alpha`，对低空与高空的状态导数、阵风速度和阵风角速率线性混合。

速度滤波器与角速率滤波器的具体形式均按源码实现构造为一阶或二阶连续滤波器；文档不扩展到未在代码中出现的其他 Dryden 变体。

## Units and Frames

- 外部输入空速、高度、尺度长度和翼展采用 SI 单位。
- 内部实现会转换到 `ft` / `ft/s` 进行 MIL 经验公式计算，然后将速度结果再转换回 `m/s`。
- 输出 `gust_vel_body` 和 `gust_omega_body` 均位于 `BODY` 坐标系。

## Behavior Notes

- 当 `turb_prob <= 1e-3` 时，源码将状态导数和输出全部置零，可视为关闭湍流。
- 低空阵风先在风轴/地轴关系中旋转，再依据 `quat` 转回机体系。
- 高空实现采用各向同性输出近似：`gust_body_high = [u, v, w]`。

## Typical Use

- 闭环控制系统抗扰性评估
- 风场注入后的飞行动力学响应验证
- Monte Carlo 或批量仿真中的随机扰动源

## Example

```python
gust = system.add_block(DrydenTurbulence, name="gust", parent=system)
```

## See Also

- [Wind](/std/blocks/wind)
- [SteadyWind](/std/blocks/steady-wind)
- [units](/std/libs/units)
