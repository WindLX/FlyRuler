# 块方程与参数化

四旋翼特有的方程位于 `models/fr_quad/src/fr_quad/components/`。每个模块拥有自己的配置、默认参数、校验和实现；`config.py` 只组合这些配置并读取 TOML。

## 块

| 文件 | 局部配置与块 | 方程 |
| --- | --- | --- |
| `components/mass.py` | `MassConfig`、`MassProperties` | 标称质量与惯量按 `1+delta` 缩放，扰动裁剪到局部 `±relative_limit`；惯量六个独立分量镜像构造对称张量，逆张量由余子式除以行列式得到 |
| `components/rotor.py` | `MotorConfig`、`QuadRotorMotor` | 指令仿射到 PWM，裁剪后查表得到非负目标 RPM；`drpm/dt=(target-rpm)/tau`，步末转速约束为非负 |
| 同上 | `RotorLoadsConfig`、`QuadRotorAerodynamics` | 转速查表给出推力，X 型力臂产生滚转/俯仰力矩，角速度平方产生偏航反扭矩，气流速度产生正则化二次阻力 |
| `components/sensor.py` | `SensorNoiseConfig`、`QuadSensor` | 拼接 19 维物理反馈；`measurement=clean+noise*flat_std()` |
| `components/wind.py` | `ExternalWind` | `wind_body=dcm.T@wind_ned`，无需额外配置 |

X 型布局中令 $a=r\sin(45^\circ)$，FR/RL/FL/RR 的平面坐标依次为 $(a,a),(-a,-a),(a,-a),(-a,a)$。由 $M_i=r_i\times(0,0,-T_i)$，直接得到：

$$
M_x=a(-T_0+T_1+T_2-T_3),\qquad M_y=a(T_0-T_1+T_2-T_3).
$$

偏航反扭矩为 $M_z=\sum_i d_i k_Q\omega_i^2(1+\delta_{Q,i})$，其中 $\omega_i=\max(\mathrm{RPM}_i,0)\,2\pi/60$，$d_i$ 是作用在机体上的扭矩符号。推力先裁剪到标称上限，再乘相对扰动；因此扰动工况可以超过标称上限。

逐轴阻力采用 $F_{D,j}=-\tfrac12 c_D(1+\delta_{D,j})v_j\operatorname{smooth\_abs}(v_j)$。速度正则化尺度由 `drag_speed_epsilon` 给出，避免零气流时导数不有限；四后端共用这份表达式，不在物理块中做后端分支。

## 参数化

`QuadRotorConfig` 聚合 `mass`、`motor`、`aero`、`ground`、`sensor_noise`，TOML 使用同名节。质量和气动各自拥有 `relative_limit`，实际扰动是运行时参数，不是编译配置中的随机样本。更换标称值需要重新 prepare；修改运行时参数不需要重编译。

局部 pydantic 配置是冻结对象，表格与惯量使用不可变 tuple。惯量只接受明确的 3×3 张量，校验有限、对称、正定；不存储第二份可漂移的配置逆惯量。逆惯量由质量块根据运行时张量计算。逐项相对惯量扰动保持对称，但任意正定标称张量在扰动后不一定正定，使用者需选择保持可逆且物理有效的扰动范围。

标定轴和表值长度相同、至少两个有限点，轴严格递增；质量、电机时间常数和正则化速度尺度为正，指令与 PWM 区间有序，旋向包含四个 ±1。std `GroundContactConfig` 保持其自身可变配置契约，不由模型包复制定义。

## 公开接口

公开名以 `fr_quad.__all__` 为准：

| 分组 | 代表名字 | 用途 |
| --- | --- | --- |
| 系统 | `QuadSystem` | 纯物理装配 |
| 配置 | `QuadRotorConfig`、`load_config` 与四个局部配置 | 默认值、校验与装载 |
| 模型使用 | `build_initial_state`、`build_input`、`read_observation`、`Observation` | 主机初值、原生输入与物理观测 |
| 布局 | `QuadPaths`、`ROTOR_ORDER`、`Y_INDEX` 与通道维度 | 路径重定位、固定物理通道语义 |
| 物理块 | `MassProperties`、`QuadRotorMotor`、`QuadRotorAerodynamics`、`ExternalWind`、`QuadSensor` | 直接组合局部物理能力 |

地面接触配置与块从 `fly_ruler_std.blocks.physics` 导入，模型包不重复导出 std 名字。

## 端口与参数

| 方向 | 默认完整路径 | 维度 | 说明 |
| --- | --- | --- | --- |
| 输入 | `Root::motor_cmds` | `(4,)` | FR/RL/FL/RR 指令 |
| 输入 | `Root::wind_ned` | `(3,)` | NED 风速，m/s |
| 输入 | `Root::sensor_noise` | `(19,)` | 标准化噪声 |
| 参数 | `Root.mass::mass_unc` | `(1,)` | 相对质量扰动 |
| 参数 | `Root.mass::inertia_unc` | `(6,)` | `[xx,yy,zz,xy,xz,yz]` 惯量扰动 |
| 参数 | `Root.aero::thrust_unc` | `(4,)` | 逐旋翼推力扰动 |
| 参数 | `Root.aero::drag_unc` | `(3,)` | 逐轴阻力扰动 |
| 参数 | `Root.aero::torque_unc` | `(4,)` | 逐旋翼反扭矩扰动 |
| 输出 | `Root::clean_y`、`Root::y` | 各 `(19,)` | 无噪声物理反馈与带噪测量 |

刚体与转速从 `model.x` 按完整路径访问；质量、风、接触和气动载荷从 `model.effects` 读取。完整诊断目录见 `QuadPaths.effects`，不要把诊断向量偏移写进调用方。

## 怎么验证

- 配置与标定表：`just test-one tests/test_config.py`。
- 推进动态、单旋翼 X 型力矩与旋向：`just test-one tests/test_rotor.py`。
- 质量、接触、噪声与风：`just test-one tests/test_extended_model.py`。
- 主机/原生数组边界与路径：`just test-one tests/test_model_tools.py`。

## 相关页面

- [装配与语义边界](/dev/components/quad/01-architecture)：接线与合力
- [验证与扩展](/dev/components/quad/03-verification)：完整验证入口
- [quad 配置手册](/guide/components/quad/01-build)：配置用法
