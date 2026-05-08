# Modeling Conventions

本页定义 `fly_ruler_std` 文档中的统一坐标、姿态、单位与记录约定。除非单个 Block 或 library 页面显式声明其他约束，下列规则应视为标准语义。

## Description

FlyRuler 标准库面向飞行器动力学仿真，因此大量接口采用航空航天领域常见的 `NED`、`BODY`、迎角/侧滑角、地理坐标与工程单位混合输入方式。文档以源码实现为准，而不是以教材中的一般化定义为准。

## Frames

| 名称 | 含义 | 轴向约定 |
| --- | --- | --- |
| `NED` | 导航/局部切平面坐标系 | North, East, Down |
| `BODY` | 机体系 | X 向前, Y 向右, Z 向下 |
| `STABILITY` | 稳定轴系 | 由 `BODY` 绕 Y 轴按迎角 `alpha` 旋转得到 |
| `WIND` | 气流轴系 | 由 `STABILITY` 绕 Z 轴按侧滑角 `beta` 旋转得到 |

`coordinates.py` 中的 `CoordinateTransformer` 采用以 `BODY` 为枢纽的变换策略：任意变换都会先归一到 `BODY`，再变换到目标坐标系。

## Attitude Representation

| 表示 | 约定 |
| --- | --- |
| Quaternion | `[q0, q1, q2, q3]`，标量在前 |
| Euler Angles | `[roll, pitch, yaw]` |
| Euler Sequence | `Z-Y-X` |
| DCM | 若 `q_ab` 表示 A 到 B 的旋转，则 `DCM @ v_a = v_b` |

`RigidBody6DOF` 的 `quat` 状态与输出 `DCM`、`euler_angles` 均遵循上述约定。

## Units

默认 SI 单位如下：

| 物理量 | 默认单位 |
| --- | --- |
| 长度 | `m` |
| 速度 | `m/s` |
| 角速度 | `rad/s` |
| 加速度 | `m/s^2` |
| 力 | `N` |
| 力矩 | `N*m` |
| 质量 | `kg` |
| 惯量 | `kg*m^2` |

工程输入中存在少量特例：

- `SteadyWind.wind_direction` 使用 `deg`。
- `WGS84Gravity.lla` 的纬经度使用 `deg`，高度使用 `m`。
- `Atmosphere.atmos76()` 使用米制高度输入。

## Port Naming

标准库端口遵循以下习惯：

| 前缀/后缀 | 含义 |
| --- | --- |
| `pos_*` | 位置 |
| `vel_*` | 线速度 |
| `omega_*` | 角速度 |
| `acceleration_*` | 线加速度 |
| `moment_*` | 力矩 |
| `force_*` | 力 |
| `*_body` | `BODY` 坐标系 |
| `*_ned` | `NED` 坐标系 |
| `*_lla` | `[lat, lon, alt]` 地理坐标 |

## State and Parameter Semantics

| 前缀 | Recorder 前缀 | 含义 |
| --- | --- | --- |
| continuous state | `x:` | 连续状态 |
| discrete state | `xd:` | 离散状态 |
| output | `y:` | 模型输出 |
| input | `u:` | 模型输入 |
| parameter | `p:` | 模型参数 |
| monitor | `monitor:` | 监测探针 |

## Recorder Column Mapping

`Recorder.save()` 会将结构化变量展平成 Parquet 列，规则如下：

| 变量形状 | 列名格式 | 示例 |
| --- | --- | --- |
| 标量 | `prefix:key` | `y:output_y` |
| 向量 | `prefix:key[i]` | `x:plant.x[0]` |
| 矩阵 | `prefix:key[i,j]` | `p:ss.A[1,0]` |

固定保留列：

- `batch`
- `step`
- `time`

这套命名规则是 `fly_ruler_plot` 识别批次、时间轴和信号树的基础。

## Typical Use

- 在多坐标系模型中，先用 `coordinates` 明确语义，再连接 `RigidBody6DOF`、风场或气动模型。
- 需要同时交付仿真与可视化时，尽量沿用标准端口命名和 Recorder 约定，避免后处理阶段重新映射列名。

## See Also

- [coordinates](/std/libs/coordinates)
- [rotation](/std/libs/rotation)
- [Physics](/std/blocks/physics)
- [Wind](/std/blocks/wind)
