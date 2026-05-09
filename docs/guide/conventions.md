# 建模约定

FlyRuler 标准库中的模型、端口、单位和数据记录格式遵循以下统一约定。除非单个 Block 显式声明例外，这些规则即为默认语义。

## 坐标系

| 名称        | 含义                  | 轴向                          |
| ----------- | --------------------- | ----------------------------- |
| `NED`       | 导航/局部切平面坐标系 | North (x), East (y), Down (z) |
| `BODY`      | 机体系                | 前 (x), 右 (y), 下 (z)        |
| `STABILITY` | 稳定轴系              | BODY 绕 Y 旋转 -α             |
| `WIND`      | 气流轴系              | STABILITY 绕 Z 旋转 -β        |

变换策略（`CoordinateTransformer`）：所有路径先归一化到 BODY，再变换到目标坐标系。

## 姿态表示

| 表示           | 约定                                     |
| -------------- | ---------------------------------------- |
| 四元数         | `[q0, q1, q2, q3]`，标量在前             |
| Euler 角       | `[roll, pitch, yaw]`，单位 rad           |
| Euler 序列     | Z-Y-X                                    |
| $\mathrm{DCM}$ | 若 `q_ab` 表示 A→B，则 `DCM @ v_a = v_b` |

## 默认 SI 单位

| 物理量 | 单位                                |
| ------ | ----------------------------------- |
| 长度   | $\mathrm{m}$                        |
| 速度   | $\mathrm{m} \/ \mathrm{s }$         |
| 角速度 | $\mathrm{rad} / \mathrm{s}$         |
| 加速度 | $\mathrm{m} \/ \mathrm{s}^2$        |
| 力     | $\mathrm{N}$                        |
| 力矩   | $\mathrm{N} \cdot  \mathrm{m}$      |
| 质量   | kg                                  |
| 惯量   | $\mathrm{kg} \cdot  \mathrm{m}^{2}$ |

### 例外（工程输入）

- `SteadyWind.wind_direction` → **deg**
- `WGS84Gravity.lla` 纬经度 → **deg**
- `Atmosphere.atmos76()` 高度 → **m**（内部转位势高度）

## 端口命名

| 前缀/后缀        | 含义                        |
| ---------------- | --------------------------- |
| `pos_*`          | 位置                        |
| `vel_*`          | 线速度                      |
| `omega_*`        | 角速度                      |
| `acceleration_*` | 线加速度                    |
| `moment_*`       | 力矩                        |
| `force_*`        | 力                          |
| `*_body`         | BODY 坐标系                 |
| `*_ned`          | NED 坐标系                  |
| `*_lla`          | [纬度, 经度, 高度] 地理坐标 |

## Recorder 列命名

| 变量类型 | 前缀       | 示例              |
| -------- | ---------- | ----------------- |
| 连续状态 | `x:`       | `x:plant.x[0]`    |
| 离散状态 | `xd:`      | `xd:buffer`       |
| 输出     | `y:`       | `y:position`      |
| 输入     | `u:`       | `u:control_input` |
| 参数     | `p:`       | `p:plant.A[1,0]`  |
| 监测     | `monitor:` | `monitor:speed`   |

展平规则：

| 形状 | 列名格式           |
| ---- | ------------------ |
| 标量 | `prefix:name`      |
| 向量 | `prefix:name[i]`   |
| 矩阵 | `prefix:name[i,j]` |

固定保留列：`batch`, `step`, `time`。这套规则是 `fly_ruler_plot` 识别批次、时间轴和信号树的基础。

## 相关页面

- [coordinates](/guide/libs/coordinates)
- [rotation](/guide/libs/rotation)
- [RigidBody6DOF](/guide/blocks/physics/rigid-body-6dof)
- [Recorder](/guide/runtime/recorder)
