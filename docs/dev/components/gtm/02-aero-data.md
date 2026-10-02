# 块方程与气动数据

五个块文件在 `models/fr_gtm/src/fr_gtm/blocks/`：`aero.py`（481 行，核心）、`engine.py`（139 行）、`mass.py`（64 行）、`sensor.py`（118 行）、`wind.py`（97 行）。这一章说明每块实现什么方程、数据往哪儿放、以及改数据时必须守住的约定。

## 气动流水线

`Aero` 的输入是 `actuators (4,)`、`position (3,)`、`velocity (3,)`、`quat (4,)`、`omega_body (3,)`、`wind_uvw (3,)` 与 `wind_omega (3,)`，全部走国际单位制。流水线分四步：

1. **大气与来流**：由 `quat` 得 `dcm_body_to_ned`，`vel_ned = dcm @ velocity`，高度取 `-position[2]`，航迹角取 `atan2(-vel_ned[2], smooth_norm(vel_ned[0:2]))`；相对气流速度是 `air_velocity = velocity - wind_uvw`，相对角速度是 `air_omega = omega_body - wind_omega`，即动导分解前先扣掉突风角速度。
2. **气流角与状态量**：`body_vel_to_aero_regularized(air_velocity, speed_epsilon=1e-3)` 给出真空速与弧度制的迎角、侧滑角，块边界立刻换算成度；`atmos76(altitude)` 给出密度、声速与压力比，于是 `qbar = 0.5*rho*tas**2`、`mach = tas/a`、`VE = tas*sqrt_density_ratio`。
3. **系数合成**：静态项、操纵项与动导项相加，再乘 `qbar` 与参考面积得到载荷。
4. **载荷到重心**：力取前三个通道；力矩系数乘参考长度 `[b, Cbar, b]`，再用 `cross(arm, force)` 把载荷从气动参考点平移到配置重心，其中 `arm = ref_cg - cg_pos0`。

## 气动数据契约

| 约定 | 内容 |
| --- | --- |
| 表资源 | `models/fr_gtm/src/fr_gtm/data/aero_tables.npz`，由 `resources.py` 读取并校验，存放在 `cfg.aero.tables`，以 `Field(exclude=True)` 排除序列化 |
| 系数顺序 | `[CX, CY, CZ, Cl, Cm, Cn]`，前三通道是力系数，后三通道是力矩系数 |
| 雷诺数表方向 | 原始数据先 `flatten(order="F")` 再 reshape 成 `(len(altitude_ft), len(mach_bp))`，沿用 gtm_ad 的 MATLAB 展开 |
| 静态系数 | 三维线性插值器，网格 `[alpha_c2, beta_c2, reynolds_c2]`，`n_out=2` 一次给出 CX 与 CZ |
| 升降舵 | 四个力臂 `arm_left_out`、`arm_left_in`、`arm_right_in`、`arm_right_out` 累加 `contribution = eye(6)` 并写 `contribution[3,2] = arm`、`contribution[5,0] = -arm` |
| 构型增量 | `flap = [-0.0282,0,-0.2989,0,0.0728,0]*2`、`gear = [-0.016,0,0.014,0,-0.008,0]*2`；半襟翼乘 0.5，全襟翼加 `flap`，全襟翼加起落架再加 `gear`，`normal` 全零 |
| 操纵导数 | 升降舵用四维网格 `[alpha_ele, beta_ele, stab_ele, elev_bp]`（`n_out=3`），`elevator_delta = 0.25*(table(alpha,beta,0,elevator) - stabilizer)`；副翼用 `table(alpha,-beta,-aileron)*[1,-1,1,-1,1,-1] + table(alpha,beta,aileron)`；方向舵用 `where(rudder>=0, -(table(alpha,-beta,-rudder)-table(alpha,-beta,0)), table(alpha,beta,rudder)-table(alpha,beta,0))` |
| 方向舵零点 | 上面的单侧写法在零点保持单侧导数；旧写法在 CasADi/JAX 下会因 `sign(0)=0` 误报零舵效 |
| 动导系数 | `_hykal(alpha, beta, tas, pqr, span, chord)` 做 Kalviste 速率拆分，分母带 `abs(cacb)>1e-10`、`abs(p)>1e-10` 等安全分支 |
| 不确定度顺序 | 运行时扰动按 gtm_ad 的 31 参数顺序排列：`c_static_unc(6)`、`c_e_unc(3)`、`c_a_unc(6)`、`c_r_unc(6)`，落在风与质量参数之后 |

`resources.py` 用有类型的资源组保存雷诺数、基本机体、操纵面和动导表。加载时检查轴有限、严格递增，表值有限且形状与各轴和输出通道数一致；数组从 `cfg.aero.tables.reynolds`、`basic_airframe`、`control_surfaces`、`dynamic_derivatives` 读取。配置层仅保存操纵面力臂、动导参考长度与力矩换算参数；构型和缩放由 `GTMConfig.default/load` 派生。修改资源内容不改变源表轴序或单位转换。

## 块方程

| 块 | 方程要点 | 输出 |
| --- | --- | --- |
| `Engine` | 油门经 `polyval(throttle_coefficients, throttle)` 得参考转速；`ram_drag = ram_drag_coeff*qbar*S`；`thrust = polyval(thrust_coefficients, rpm)*T_gain*pressure_ratio - ram_drag`，再 `max(...,0)`；轴动量由轴径、轴长、密度与角速度换算，两台发动机角动量按 `_engine_direction(angles_deg) = [cos(a1)cos(a2), sin(a2), -sin(a1)cos(a2)]` 合成；`moment = cross(omega_body, angular_momentum) + cross(arm_l, thrust_l) + cross(arm_r, thrust_r)`，力臂是发动机位置减重心 | `force (3,)`、`moment (3,)` |
| `Mass` | `weight = w0*(1+weight_unc[0])`、`mass = weight/gravity_acc`；六个惯量按 `nominal*(1+unc)` 缩放，顺序 `[Ixx, Iyy, Izz, Ixz, Iyz, Ixy]`；惯量矩阵按符号约定填入，行列式用闭式表达并 `max(det, 1e-8)` 兜底，逆由代数余子式除以行列式 | `weight (1,)`、`mass (1,)`、`inertia (3,3)`、`inertia_inv (3,3)` |
| `Wind` | 三个公开参数 `wind_speed`、`wind_direction`（弧度）、`turbulence_level`；风切变由 `WindShear(runway_altitude=...)` 提供，稳态风由 `SteadyWind(enable_wind_shear=True)` 组合，紊流由 `DrydenTurbulence` 以 `wing_span=cfg.aircraft.b`、最小空速 0.1 与最小尺度 0.1 配置；空速取 `smooth_norm(velocity, epsilon=1e-3)`；门控 `turbulence_level > 1e-3` 时透传白噪声，否则送零向量 | `uvw`、`omega`、`steady`、`gust` |
| `Sensor` | 17 个物理通道顺序固定：gamma、alpha、beta、V、altitude、`degrees(euler)` 的 phi/theta/psi、`degrees(omega_body)` 的 p/q/r、nz、qbar，以及四个作动器位置 `[elevator, aileron, rudder, throttle]`；`feedback = bias + scale*clean_feedback + noise*noise_std`，噪声输入 17 维；第 17 通道 bias 为 0、scale 为 1、noise_std 为 0，等价于油门原样透传 | `clean_feedback (17,)`、`feedback (17,)` |

## 运行时参数面

`model.p` 暴露 11 个路径、33 个数值，全部可运行时改写而免重编译：

| 路径 | 维度 | 单位 | 作用 |
| --- | --- | --- | --- |
| `Root.aero::c_static_unc` | 6 | — | 静态系数相对增量 |
| `Root.aero::c_e_unc` | 3 | — | 升降舵系数相对增量 |
| `Root.aero::c_a_unc` | 6 | — | 副翼系数相对增量 |
| `Root.aero::c_r_unc` | 6 | — | 方向舵系数相对增量 |
| `Root.mass::weight_unc` | 1 | — | 重量相对增量 |
| `Root.mass::inertia_unc` | 6 | — | 惯量相对增量，顺序 `[Ixx, Iyy, Izz, Ixz, Iyz, Ixy]` |
| `Root.wind.params::wind_speed` | 1 | m/s | 稳态风速 |
| `Root.wind.params::wind_direction` | 1 | rad | 风来向 |
| `Root.wind.params::turbulence_level` | 1 | — | 紊流强度，兼作 Dryden 门控 |
| `Root.wind.dryden::wind_speed_low` | 1 | m/s | Dryden 低频风速 |
| `Root.wind.dryden::scale_length_high` | 1 | m | Dryden 高频尺度长度 |

## 改这里的连带影响

改系数顺序或参考长度会让力矩失配，跨后端比较仍可能一致，只有冻结参考能发现；改不确定度向量顺序会同时影响 `PDIM` 与参数路径文档；改 17 通道顺序会移动 `feedback_y` 的每一列，控制器与 Proto 投影都要同步；改构型增量或含襟翼构型会移动配平点。

## 怎么验证

- `just test-one tests/test_reference.py`：与外部 `gtm_ad` 冻结参考的系数与载荷对比。
- `just test-one tests/test_backends.py`：四个后端在逐步轨迹上的偏差。
- `just example-trim`：配平点是否仍落在同一姿态与油门附近。
- `just example-inspect`：`n_p` 与 `model.p.keys` 是否与参数面一致。

## 相关页面

- [装配与语义边界](/dev/components/gtm/01-architecture)：配置派生与系统接线
- [验证与扩展](/dev/components/gtm/03-verification)：命令与扩展点
- [gtm 配置参考](/api/gtm/config)：字段与默认值
