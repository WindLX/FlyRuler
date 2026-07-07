# DrydenTurbulence

MIL-F-8785C Dryden 随机湍流模型。以白噪声驱动，输出机体系阵风速度和角速率。

## 端口

### 输入

| 名称        | 维度 | 单位                       | 说明                        |
| ----------- | ---- | -------------------------- | --------------------------- |
| `noise`     | (4,) | —                          | [nu, nv, nw, np] 带限白噪声 |
| `airspeed`  | (1,) | $\mathrm{m} / \mathrm{s }$ | 真空速                      |
| `altitude`  | (1,) | $\mathrm{m}$               | 高度                        |
| `wind_dir`  | (1,) | $\mathrm{rad}$             | 风向                        |
| `turb_prob` | (1,) | —                          | 湍流强度索引                |
| `quat`      | (4,) | —                          | Body→Earth 四元数           |

### 输出

| 名称              | 维度 | 单位                        | 说明                       |
| ----------------- | ---- | --------------------------- | -------------------------- |
| `gust_vel_body`   | (3,) | $\mathrm{m} / \mathrm{s }$  | 机体系阵风速度 [u, v, w]   |
| `gust_omega_body` | (3,) | $\mathrm{rad} / \mathrm{s}$ | 机体系阵风角速度 [p, q, r] |

## 状态（8 个连续状态）

| 名称   | 维度 | 说明         |
| ------ | ---- | ------------ |
| `u_gw` | (1,) | 纵向阵风滤波 |
| `v_gw` | (2,) | 横向阵风滤波 |
| `w_gw` | (2,) | 垂向阵风滤波 |
| `p_gw` | (1,) | 滚转阵风滤波 |
| `q_gw` | (1,) | 俯仰阵风滤波 |
| `r_gw` | (1,) | 偏航阵风滤波 |

## Config

| 字段                       | 类型  | 默认值 | 说明                                      |
| -------------------------- | ----- | ------ | ----------------------------------------- |
| `wind_speed_low`           | float | None   | 覆盖参数默认值；为 None 时使用 `15.0` m/s |
| `scale_length_high`        | float | None   | 覆盖参数默认值；为 None 时使用 `533.4` m  |
| `wing_span`                | float | None   | 覆盖参数默认值；为 None 时使用 `10.0` m   |
| `expose_wind_speed_low`    | bool  | True   | 是否声明低空风速为运行时参数              |
| `expose_scale_length_high` | bool  | True   | 是否声明高空尺度长度为运行时参数          |
| `expose_wing_span`         | bool  | True   | 是否声明翼展为运行时参数                  |

## 参数

| 名称                | 维度 | 默认值                      | 单位                       | 说明         |
| ------------------- | ---- | --------------------------- | -------------------------- | ------------ |
| `wind_speed_low`    | (1,) | `config.wind_speed_low`     | $\mathrm{m} / \mathrm{s }$ | 低空风速基准 |
| `scale_length_high` | (1,) | `config.scale_length_high`  | $\mathrm{m}$               | 高空尺度长度 |
| `wing_span`         | (1,) | `config.wing_span`          | $\mathrm{m}$               | 翼展         |

## 数学模型

源码将模型分三段：

1. **低空（< 1000 ft）**：用 `altitude` 和 `wind_speed_low` 计算尺度长度 L 和标准差 σ
2. **高空（> 2000 ft）**：查表得到 σ，使用 `scale_length_high`
3. **过渡段（1000~2000 ft）**：在高低空之间线性插值

各通道的滤波器形式按 MIL-F-8785C 实现为一阶或二阶连续传递函数。

## 使用说明

- `DrydenTurbulence` 只实现标准湍流成形滤波；是否按场景关闭湍流由上层模型处理
- 空速和高度输入为 SI 单位，内部转换为 ft/fts 计算后再转回
- 输出在 BODY 坐标系，可直接叠加到 `RigidBody6DOF` 的力/力矩输入

## 示例

```python
from fly_ruler_std.blocks.wind import DrydenTurbulence

gust = DrydenTurbulence(name="gust")
```

## 相关页面

- [SteadyWind](/guide/blocks/wind/steady-wind)
- [WindShear](/guide/blocks/wind/wind-shear)
- [RigidBody6DOF](/guide/blocks/physics/rigid-body-6dof)
