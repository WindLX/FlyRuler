# quad 实现：建模、参数与验证

`fr_quad` 是纯 Python 模型包：它不维护自己的积分器，也不复制六自由度方程，而是用 core 的声明 API 把 std 的标准块、自己的气动与推进块和一份标定表组装成可编译系统。这页说明分层与块组织、动力学与气动/推进各自的来源、参数如何声明与校验，以及改动某个部件时要动哪个文件、先跑哪条验证。使用方式见[quad 组件](../../guide/components/quad.md)。

## 架构原理

```mermaid
flowchart TB
    subgraph pkg["fr_quad（纯 Python 模型包）"]
        sys["system：QuadSystem 装配、初值构造<br/>合力与比力组装"]
        cfg["config：QuadRotorConfig、load_config<br/>校验、求逆、不确定度范围"]
        blocks["blocks：mass / rotor / sensor / wind<br/>标定表插值、X 型力矩、向量模型"]
    end
    std["fly_ruler_std：RigidBody6DOFQuaternion、ConstantGravity<br/>GroundContact、Recorder"]
    core["fly_ruler_core：声明 DSL、编译与后端 lowering"]
    backend["NumPy / CasADi / JAX / native 上的可执行函数"]
    pkg --> std
    std --> core
    core --> backend
```

**system** 是唯一的装配点。`QuadSystem.build("Root", cfg)` 创建顶层 IR，并实例化八个块：`MassProperties`、`RigidBody6DOFQuaternion`、`QuadRotorMotor`、`QuadRotorAerodynamics`、`ConstantGravity`、`ExternalWind`、`GroundContact`、`QuadSensor`。刚体用 std 的六自由度块，参数打开 `enable_external_mass=True`、关掉大地坐标输出；重力用 `ConstantGravity`，质量由 `mass.mass` 喂入；地面接触直接用 std 的多点接触块，模型包只提供四点滑橇的默认配置。

合力与力矩也在这一层拼装：`aero.force_body + ground.force_body` 再加上姿态旋转后的重力 `rb.DCM.T @ gravity.g_ned` 写回 `rb.force_body`，力矩只含气动与地面两项；比力输出 `specific_force_body` 取气动力与地面力之和除以质量，排除重力、包含地面支撑力。系统把 21 个信号用 `fr.export` 提升为根输出，包括位置、速度、姿态、转速、气动与地面力/力矩、四个接触力分量、接触点计数，以及 19 维的 `clean_y` 与 `y`。

**blocks** 分四个文件写方程：

- `models/fr_quad/src/fr_quad/blocks/mass.py` 的 `MassProperties` 接收运行时不确定度参数 `mass_unc` 与 `inertia_unc`，把标称值按 `1+delta` 缩放并裁剪到 `±relative_limit`，输出 `mass`、`inertia` 与闭式求逆的 `inertia_inv`，四条后端路径共用同一段表达式。
- `models/fr_quad/src/fr_quad/blocks/rotor.py` 的 `QuadRotorMotor` 把归一化指令仿射到 PWM、裁剪到饱和区间、按 `pwm_to_rpm` 表线性插值得到目标转速，再用一阶时间常数 `motor_time_constant` 推进转速，负转速经约束截到零。
- 同文件的 `QuadRotorAerodynamics` 用 `rpm_to_thrust` 表给出单旋翼推力，裁剪到 `[0, thrust_saturation_max]`；滚转与俯仰力矩由 `arm_length` 沿 X 型 45° 力臂分解，偏航力矩是 `z_torque_coefficient * omega^2 * motor_directions` 的二次反扭矩，气动阻力是 `-v_air * |v_air| * drag_coefficient * 0.5` 的二次项。
- `models/fr_quad/src/fr_quad/blocks/sensor.py` 的 `QuadSensor` 把位置、速度、欧拉角、角速度、比力与转速拼成 19 维向量，`measurement = clean + noise * flat_std()`。
- `models/fr_quad/src/fr_quad/blocks/wind.py` 的 `ExternalWind` 把 NED 风按姿态矩阵转成机体系：`wind_body = dcm.T @ wind_ned`。

**参数化** 用 pydantic 模型加一张 TOML。`QuadRotorConfig` 的字段默认值就是实测标定表；`load_config` 读 `models/fr_quad/config.toml` 的 `uav_model` 与 `fm_model` 两节，把 `pwm_to_rpm_table`、`rpm_to_thrust_table` 读进同名字段（TOML 键与字段同名，便于从配置反查），惯量接受扁平的 9 个数或嵌套 3×3 并统一 reshape；`model_post_init` 求逆并校验惯量形状、对称与正定，否则抛 `ValueError`。质量、惯量、推力、阻力与反扭矩的不确定度是参数信号而不是配置字段，运行时改这些参数不用重新编译。

### 语义边界

- **单位与坐标系显式声明**：世界 NED、机体 FRD、机体 z 向下、推力沿机体 -z；除含 RPM 或 PWM 的键，配置一律用 SI。
- **四元数是 SO3 状态**：scalar-first 的 `[w, x, y, z]` 表示机体相对 NED，编译产物按 SO3 流形积分，`so3_integrator` 可换。
- **旋翼顺序固定**：`0` 右前、`1` 左后、`2` 左前、`3` 右后，它同时决定力矩力臂与偏航反扭矩符号，改动要带数值回归。
- **刚体与地面方程来自 std**：模型包只做装配、参数与布局，不复制六自由度方程与接触算法。
- **标定表是标称值**：`initial_rpm` 是标称近似悬停转速；接触开启且间隙为零时，非零初始转速会额外产生升力，属于非平衡初值。
- **气动是简化模型**：不建模旋翼入流、桨叶挥舞、地面效应与旋翼陀螺惯量，标定表外插只在饱和裁剪范围内有意义。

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

根系统的端口与关键输出按完整路径访问：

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

输出侧，`Root::pos_ned`、`Root::vel_ned`、`Root::vel_body`、`Root::quat`、`Root::omega_body`、`Root::euler`、`Root::rpm` 给出运动与转速；`Root::specific_force_body`、`Root::wind_body`、`Root::air_velocity_body` 给出比力与气流；`Root::ground_force_body`、`Root::ground_moment_body`、`Root::ground_penetrations`、`Root::ground_normal_forces`、`Root::ground_longitudinal_forces`、`Root::ground_lateral_forces`、`Root::ground_contact_count` 给出接触诊断；`Root::clean_y` 与 `Root::y` 是 19 维传感器向量的真值与测量。逐条签名与示例见 [API 参考](../../api/quad/index.md)。

## 扩展点

路径从仓库根写全，验证命令在 `models/fr_quad/` 目录下执行：

| 改动目标与源码位置 | 首先验证 |
| --- | --- |
| **系统装配、块连接与合力组装**：`models/fr_quad/src/fr_quad/system.py` | `just test-one tests/test_extended_model.py` |
| **标称参数、惯量校验与不确定度范围**：`models/fr_quad/src/fr_quad/config.py` | `just test-one tests/test_config.py` |
| **标定表数值与坐标约定**：`models/fr_quad/config.toml` | `just test-one tests/test_config.py`、`just example-trim` |
| **推进动态与旋翼顺序、旋向**：`models/fr_quad/src/fr_quad/blocks/rotor.py` | `just test-one tests/test_rotor.py` |
| **质量与惯量的运行时缩放**：`models/fr_quad/src/fr_quad/blocks/mass.py` | `just test-one tests/test_extended_model.py` |
| **传感器通道顺序与标准差**：`models/fr_quad/src/fr_quad/blocks/sensor.py`、`models/fr_quad/src/fr_quad/config.py` | `just test-one tests/test_extended_model.py` |
| **风与地面接线**：`models/fr_quad/src/fr_quad/system.py`、`models/fr_quad/src/fr_quad/blocks/wind.py` | `just test-one tests/test_extended_model.py` |
| **示例脚本**：`models/fr_quad/examples/` | `just test-examples` |

改动标定表、质量或惯量会让既有配平、线性化与 native 产物失效，需要重跑对应的最窄用例与 `just example-trim`；改布局或旋翼顺序还要重跑跨后端对比。加一条新能力时，先确认它属于这架四旋翼而不属于通用块，再在 `blocks/` 里用 core 的声明 API 写方程，最后补一条独立于实现的数值判据。

## 验证

| 命令 | 覆盖范围 |
| --- | --- |
| `just check-lint` | 模型包源码、测试与示例的 lint 与格式 |
| `just check-types` | `src/`、`tests/`、`examples/` 的类型检查 |
| `just check` | `check-lint` 与 `check-types` 依次执行 |
| `just test-one tests/test_quad.py` | 编译布局与维度、初值默认值、自由落体一步 |
| `just test-one tests/test_rotor.py` | 等转速零力矩、反扭矩符号与角速度平方关系、零速阻力雅可比 |
| `just test-one tests/test_extended_model.py` | 地面静态预载与摩擦、不确定度、外部风、传感器噪声、跨后端一致 |
| `just test-one tests/test_config.py` | `config.toml` 装载、惯量往返与非法输入报错 |
| `just test` | `tests/` 下全部 pytest 用例 |
| `just test-examples` | 六个示例脚本串行运行 |
| `just pre-commit` | `check` 与 `test` 组成的项目门 |

跨后端回归在 `models/fr_quad/tests/test_extended_model.py` 里参数化对比 NumPy、CasADi、JAX 与 native，缺依赖或工具链时跳过；同一份用例还覆盖地面静态预载等于重量、摩擦与水平运动反向、倾斜接触产生恢复滚转力矩，以及关闭接触后与离地标称一致。推进与气动的最窄判据在 `models/fr_quad/tests/test_rotor.py`：等转速零力矩、反扭矩随角速度平方、偏航符号按电机对给出。编译布局、初值默认值与自由落体一步在 `models/fr_quad/tests/test_quad.py`，配置装载与非法输入在 `models/fr_quad/tests/test_config.py`。改标定表或推进模型后，先跑最窄用例，再跑 `just example-trim` 确认悬停配平仍能收敛，最后跑 `just pre-commit`。

## 相关页面

- [quad 组件](../../guide/components/quad.md)：安装、使用范式与排障
- [API 参考](../../api/quad/index.md)：`fr_quad` 的完整签名与示例
- [std 实现](std.md)：复用的标准块、地面接触与记录回读
- [core 实现](core.md)：声明、编译与后端 lowering
- [开发者手册](../index.md)：分层与验证入口
