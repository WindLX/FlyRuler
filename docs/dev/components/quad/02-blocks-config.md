# 块方程与参数化

模型包里有四个块文件写这架四旋翼特有的方程，一份 pydantic 配置描述标称参数。这一章按文件讲清每个块实现什么、参数从哪儿来、哪些量在运行期可调。

## 块

| 文件 | 块 | 方程 |
| --- | --- | --- |
| `models/fr_quad/src/fr_quad/blocks/mass.py` | `MassProperties` | 接收运行时不确定度参数 `mass_unc` 与 `inertia_unc`，把标称值按 `1+delta` 缩放并裁剪到 `±relative_limit`，输出 `mass`、`inertia` 与闭式求逆的 `inertia_inv` |
| `models/fr_quad/src/fr_quad/blocks/rotor.py` | `QuadRotorMotor` | 归一化指令仿射到 PWM、裁剪到饱和区间、按 `pwm_to_rpm` 表线性插值得到目标转速，再用一阶时间常数 `motor_time_constant` 推进转速，负转速经约束截到零 |
| 同上 | `QuadRotorAerodynamics` | `rpm_to_thrust` 表给出单旋翼推力并裁剪到 `[0, thrust_saturation_max]`；滚转与俯仰力矩由 `arm_length` 沿 X 型 45° 力臂分解；偏航力矩是 `z_torque_coefficient * omega^2 * motor_directions` 的二次反扭矩；气动阻力是系数为 `drag_coefficient` 的二次项 |
| `models/fr_quad/src/fr_quad/blocks/sensor.py` | `QuadSensor` | 把位置、速度、欧拉角、角速度、比力与转速拼成 19 维向量，`measurement = clean + noise * flat_std()` |
| `models/fr_quad/src/fr_quad/blocks/wind.py` | `ExternalWind` | 把 NED 风按姿态矩阵转成机体系：`wind_body = dcm.T @ wind_ned` |

四条后端路径共用同一段表达式，块里不出现后端分支；推力与阻力都按二次项写，雅可比与线性化结果自动一致。

## 参数化

参数化用 pydantic 模型加一张 TOML。`QuadRotorConfig` 的字段默认值就是实测标定表；`load_config` 读 `models/fr_quad/config.toml` 的 `uav_model` 与 `fm_model` 两节，把 `pwm_to_rpm_table`、`rpm_to_thrust_table` 读进同名字段（TOML 键与字段同名，便于从配置反查）。惯量接受扁平的 9 个数或嵌套的 3×3 并统一 reshape；`model_post_init` 求逆并校验惯量形状、对称与正定，否则抛 `ValueError`。

质量、惯量、推力、阻力与反扭矩的不确定度是参数信号而不是配置字段：`UncertaintyConfig.relative_limit` 给出扰动上界，实际缩放写在块里，运行时改这些参数不用重新编译。

## 公开接口

公开名以 `models/fr_quad/src/fr_quad/__init__.py` 的 `__all__` 为准，按用途分组：

| 分组 | 代表名字 | 说明 |
| --- | --- | --- |
| 系统入口 | `QuadSystem` | 组装整机并导出根输出，参数为 `QuadRotorConfig` |
| 配置与装载 | `QuadRotorConfig`、`load_config` | 标称默认值、TOML 读取、惯量校验与求逆 |
| 初值构造 | `build_initial_state` | 按离地间隙与初始转速生成水平静止初值 |
| 质量与不确定度 | `MassProperties`、`UncertaintyConfig` | 运行时缩放质量与惯量，`relative_limit` 限定范围 |
| 推进 | `QuadRotorMotor` | 归一化指令到转速的一阶动态与 PWM 裁剪 |
| 气动 | `QuadRotorAerodynamics` | 推力表、X 型力矩、二次阻力与偏航反扭矩 |
| 风 | `ExternalWind` | NED 风按姿态旋转到机体系 |
| 地面 | `GroundContact`、`GroundContactConfig`、`GroundContactPointConfig` | std 的多点接触块与配置，模型包给默认滑橇 |
| 传感 | `QuadSensor`、`SensorNoiseConfig` | 19 通道向量模型与逐通道标准差 |

## 端口与参数

| 方向 | 完整路径 | 维度 | 说明 |
| --- | --- | --- | --- |
| 根输入 | `Root::motor_cmds` | `(4,)` | 归一化电机指令，顺序与旋翼顺序一致 |
| 根输入 | `Root::wind_ned` | `(3,)` | NED 风速 |
| 根输入 | `Root::sensor_noise` | `(19,)` | 标准化噪声样本 |
| 参数 | `Root.mass::mass_unc` | `(1,)` | 质量相对扰动 |
| 参数 | `Root.mass::inertia_unc` | `(6,)` | 惯量的六个独立分量扰动 |
| 参数 | `Root.aero::thrust_unc` | `(4,)` | 逐旋翼推力相对扰动 |
| 参数 | `Root.aero::drag_unc` | `(3,)` | 逐轴阻力相对扰动 |
| 参数 | `Root.aero::torque_unc` | `(4,)` | 逐旋翼反扭矩相对扰动 |

输出侧，`Root::pos_ned`、`Root::vel_ned`、`Root::vel_body`、`Root::quat`、`Root::omega_body`、`Root::euler`、`Root::rpm` 给出运动与转速；`Root::specific_force_body`、`Root::wind_body`、`Root::air_velocity_body` 给出比力与气流；`Root::ground_force_body`、`Root::ground_moment_body`、`Root::ground_penetrations`、`Root::ground_normal_forces`、`Root::ground_longitudinal_forces`、`Root::ground_lateral_forces`、`Root::ground_contact_count` 给出接触诊断；`Root::clean_y` 与 `Root::y` 是 19 维传感器向量的真值与测量。

## 怎么验证

- 改标定表数值与坐标约定：`just test-one tests/test_config.py`、`just example-trim`。
- 改推进动态、旋翼顺序与旋向：`just test-one tests/test_rotor.py`（等转速零力矩、反扭矩符号与角速度平方关系、零速阻力雅可比）。
- 改质量与惯量缩放、传感器通道：`just test-one tests/test_extended_model.py`。

直接构造 `QuadRotorConfig` 与 `load_config` 加载 TOML 都通过配置模型校验：标定轴与表值长度相同、至少两个有限点且轴严格递增；电机时间常数、质量与正则化速度尺度为正，指令及 PWM 区间有序，旋翼旋向为四个 ±1。惯量必须有限、对称正定，省略逆惯量时在校验后求逆，显式逆惯量必须与惯量一致。TOML 的 `fm_model.drag_speed_epsilon` 与直接构造使用同一个字段。

## 相关页面

- [装配与语义边界](/dev/components/quad/01-architecture)：块的接线与合力组装
- [验证与扩展](/dev/components/quad/03-verification)：完整命令与扩展点
- [quad 配置手册](/guide/components/quad/01-build)：面向使用者的配置说明
