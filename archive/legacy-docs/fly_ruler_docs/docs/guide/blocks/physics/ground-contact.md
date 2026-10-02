# GroundContact

`GroundContact` 是 `fly_ruler_std.blocks.physics` 提供的无状态、多接触点平地接触 subsystem。它把每个轮胎、滑橇或机脚建模为单边弹簧-阻尼法向接触和正则化水平摩擦，再把各接触点载荷汇总为作用于飞行器质心的 FRD 合力与合力矩。GTM、F-16 和 fr_quad 共享完全相同的方程与后端实现，只通过接触点数量、FRD 安装位置、刚度、阻尼和摩擦系数表达不同起落架。

该模型面向起飞滑跑、离地、接地、着陆回弹和无刹车滚跑等飞行动力学场景。它不是高保真轮胎模型，不包含轮速、静摩擦约束、刹车、转向、起落架收放、轮胎松弛长度、跑道坡度或地形碰撞。

## 结构

```text
position / velocity_body / dcm / omega_body
                    │
                    ├──> contact_0 ── force_body / moment_body / diagnostics
ground_down ────────┼──> contact_1 ── force_body / moment_body / diagnostics
                    ├──> ...
                    └──> contact_n ── force_body / moment_body / diagnostics
                                      │
                                      └── sum / vector pack ──> subsystem outputs
```

`GroundContact` 为每个 `GroundContactPointConfig` 实例化一个语义明确的 `GroundContactPoint` Block。`GroundPlaneParameters` 只负责把运行时参数 `ground_down` 分发给这些 Block；它不包含地面物理。整个 subsystem 没有连续或离散状态，所有输出都直接依赖当前刚体状态、跑道高度和构建期配置。

## 坐标、符号与假设

本文使用以下记号：

| 符号 | FlyRuler 信号 | 坐标/单位 | 含义 |
| --- | --- | --- | --- |
| $p_C^n$ | `position` | NED, m | 飞行器质心位置 |
| $v_C^b$ | `velocity_body` | FRD, m/s | 质心速度 |
| $R_{bn}$ | `dcm` | BODY→NED | 把 FRD 向量旋转到 NED 的方向余弦矩阵 |
| $\omega^b$ | `omega_body` | FRD, rad/s | 机体角速度 $[p,q,r]$ |
| $r_i^b$ | `point_body` | FRD, m | 第 $i$ 个接触点相对质心的位置 |
| $d_g$ | `ground_down` | NED Down, m | 无限水平跑道的 Down 坐标 |
| $e_D$ | — | NED | Down 单位向量 $[0,0,1]^T$ |

NED 的第三轴向下为正，因此接触点 Down 坐标大于 `ground_down` 表示进入跑道。跑道法向支持力指向 NED Up，即 $-e_D$。每个 `point_body=[x_{forward},y_{right},z_{down}]$` 都以当前质心为原点；若轮位来自其他 construction frame，必须先平移到质心再转换为 FRD/SI。

首版跑道是静止、无限、水平平面。`ground_down` 可以在运行时改变，但模型不计算移动跑道速度，也不根据经纬度或地形表计算局部法向。

## 端口

### 输入

| 名称            | 维度  | 单位  | 说明                      |
| --------------- | ----- | ----- | ------------------------- |
| `position`      | (3,)  | m     | 质心 NED 位置             |
| `velocity_body` | (3,)  | m/s   | 质心 FRD 速度             |
| `dcm`           | (3,3) | —     | BODY-FRD→NED 方向余弦矩阵 |
| `omega_body`    | (3,)  | rad/s | FRD 角速度                |

### 参数

| 路径 | 维度 | 单位 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| `<system>.params::ground_down` | (1,) | m | `config.ground_down` | 无限水平跑道的 NED Down 坐标 |

例如顶层模型把 subsystem 命名为 `ground` 时，完整路径是 `Root.ground.params::ground_down`。接触点位置、刚度、阻尼和摩擦系数属于构建期配置，修改它们需要重新构建模型。

### 输出

设接触点数量为 $N_c$：

| 名称 | 维度 | 单位 | 说明 |
| --- | --- | --- | --- |
| `force_body` | (3,) | N | 全部接触点作用于机体的 FRD 合力 |
| `moment_body` | (3,) | N·m | 全部接触点绕质心的 FRD 合力矩 |
| `penetrations` | ($N_c$,) | m | 各点非负穿透量，顺序与 `config.contacts` 一致 |
| `normal_forces` | ($N_c$,) | N | 各点非负法向力幅值 |
| `longitudinal_forces` | ($N_c$,) | N | 各点沿跑道前向基的有符号力 |
| `lateral_forces` | ($N_c$,) | N | 各点沿跑道右向基的有符号力 |
| `contact_count` | (1,) | — | 当前穿透量大于零的接触点数量 |

`contact_count` 是几何接触计数，不是受力点数量。启用模型时二者通常一致；`enabled=False` 时仍计算 `penetrations`，但法向力、摩擦力和 `contact_count` 都为零。

## Config

### `GroundContactConfig`

| 字段 | 类型 | 默认值 | 约束 | 说明 |
| --- | --- | --- | --- | --- |
| `enabled` | bool | `False` | — | 构建期接触载荷开关 |
| `ground_down` | float | `0.0` | finite | 跑道 NED Down 坐标，随后成为运行时参数默认值 |
| `friction_velocity_scale` | float | `0.1` | $>0$ | 摩擦在零速附近的正则化速度，m/s |
| `contacts` | list[`GroundContactPointConfig`] | 必填 | 非空、名称唯一 | 接触点配置，列表顺序也是诊断向量顺序 |

### `GroundContactPointConfig`

| 字段 | 类型 | 默认值 | 约束 | 说明 |
| --- | --- | --- | --- | --- |
| `name` | str | 必填 | FlyRuler component identifier | Block 名称和路径片段 |
| `point_body` | list[float] | 必填 | 3 个 finite 值 | 相对质心的 FRD 位置，m |
| `normal_stiffness` | float | 必填 | $>0$ | 法向弹簧刚度 $k_i$，N/m |
| `normal_damping` | float | 必填 | $\ge 0$ | 仅压入时生效的阻尼 $c_i$，N·s/m |
| `rolling_resistance_coefficient` | float | `0.02` | $\ge 0$ | 纵向摩擦系数 $\mu_{x,i}$ |
| `lateral_friction_coefficient` | float | `0.5` | $\ge 0$ | 侧向摩擦系数 $\mu_{y,i}$ |
| `max_normal_force` | float | 必填 | $>0$ | 单点法向力上限 $N_{max,i}$，N |

固定翼自由滚转机轮通常使用较小的 `rolling_resistance_coefficient` 和较大的 `lateral_friction_coefficient`。无方向滑橇或 Quad 机脚可把两者设为相同值，此时水平摩擦恢复为各向同性正则化库仑模型。

## 数学模型

### 1. 接触点刚体运动学

第 $i$ 个接触点的 NED 位置由质心平移和刚体旋转得到：

$$
p_i^n = p_C^n + R_{bn}r_i^b
$$

接触点相对质心的速度是 $\omega^b\times r_i^b$，因此其 FRD 和 NED 速度分别为：

$$
v_i^b = v_C^b + \omega^b \times r_i^b
$$

$$
v_i^n = R_{bn}\left(v_C^b + \omega^b \times r_i^b\right)
$$

这一项不能省略。例如飞机带滚转角速度接地时，左右主轮即使共享同一个质心速度，也具有不同的垂向接近速度和阻尼载荷。

### 2. 穿透量与压入速度

接触点的有符号几何穿透为 $e_D^Tp_i^n-d_g$。模型使用单边约束，只保留进入跑道的一侧：

$$
\delta_i = \max\left(e_D^Tp_i^n-d_g,\ 0\right)
$$

NED Down 速度为正表示接触点继续压入跑道。阻尼只使用非负压入速度：

$$
\dot{\delta}_i^+ = \max\left(e_D^Tv_i^n,\ 0\right)
$$

因此接触点离开跑道时阻尼不会产生“吸住地面”的负法向力。需要注意，源码还要求 $\delta_i>0$ 才产生法向力；恰好位于平面且具有向下速度的点在跨过平面前不会预先受力。

### 3. 单边弹簧-阻尼法向力

未限幅的支柱载荷是 Kelvin–Voigt 形式：

$$
\widetilde{N}_i = k_i\delta_i+c_i\dot{\delta}_i^+
$$

启用接触时，实际法向力幅值为：

$$
N_i =
\begin{cases}
\operatorname{clip}\left(\widetilde{N}_i,0,N_{max,i}\right), & \delta_i>0 \\
0, & \delta_i=0
\end{cases}
$$

`enabled=False` 时定义 $N_i=0$。$N_i$ 是非负幅值，实际作用于机体的 NED 法向力是 $-N_i e_D$。弹簧储存穿透势能并在卸载时释放，阻尼只在压入阶段耗散能量，所以模型可以自然产生受限的着陆回弹；它没有额外的恢复系数参数。

这是一种 penalty method，而不是严格的互补约束或冲量求解器。有限刚度允许有限穿透，刚度越大，接触越接近刚性约束，但显式积分所需步长通常也越小。

### 4. 跑道纵向与侧向基

直接把 NED North 当作所有轮胎的前向会使摩擦方向脱离机体航向。模型先把 body +X 轴旋转到 NED：

$$
a_i^n = R_{bn}\begin{bmatrix}1&0&0\end{bmatrix}^T
$$

再删除 Down 分量并归一化，得到水平跑道前向基：

$$
h^n = \begin{bmatrix}a_N&a_E&0\end{bmatrix}^T
$$

$$
e_x^n = \frac{h^n}{\lVert h^n\rVert+\varepsilon_R},\qquad \varepsilon_R=10^{-12}
$$

水平右向基由 NED 平面内旋转 $90^\circ$ 得到：

$$
e_y^n = \begin{bmatrix}-e_{x,E}&e_{x,N}&0\end{bmatrix}^T
$$

接触点水平速度在这两个方向上的分量为：

$$
v_{x,i}=\left(e_x^n\right)^Tv_i^n,\qquad v_{y,i}=\left(e_y^n\right)^Tv_i^n
$$

这种构造使纵向滚阻随飞机水平航向旋转，也避免把俯仰引起的垂向速度误当成跑道纵向速度。当 body +X 接近竖直时，水平投影会退化；$\varepsilon_R$ 保证表达式有限，但纵向/侧向基和摩擦会趋近零。该姿态不属于正常地面滑跑工作区。

### 5. 正则化各向异性摩擦

标准库仑摩擦在零滑移处方向不定且不可连续求值。模型使用公共速度范数：

$$
s_i=\sqrt{v_{x,i}^2+v_{y,i}^2+v_\varepsilon^2}
$$

其中 $v_\varepsilon$ 是 `friction_velocity_scale`。纵向与侧向力为：

$$
F_{x,i}=-\mu_{x,i}N_i\frac{v_{x,i}}{s_i}
$$

$$
F_{y,i}=-\mu_{y,i}N_i\frac{v_{y,i}}{s_i}
$$

负号保证摩擦始终反对当前滑移。当 $\sqrt{v_x^2+v_y^2}\ll v_\varepsilon$ 时，摩擦近似与速度成正比：

$$
F_{x,i}\approx-\frac{\mu_{x,i}N_i}{v_\varepsilon}v_{x,i},\qquad F_{y,i}\approx-\frac{\mu_{y,i}N_i}{v_\varepsilon}v_{y,i}
$$

因此零速时力严格为零，不存在除零或不确定方向。当纯纵向滑移速度远大于 $v_\varepsilon$ 时，$|F_x|\rightarrow\mu_xN$；纯侧向同理。当 $\mu_x=\mu_y=\mu$ 时：

$$
\lVert F_t\rVert=\mu N\frac{\sqrt{v_x^2+v_y^2}}{\sqrt{v_x^2+v_y^2+v_\varepsilon^2}}<\mu N
$$

这正是 fr_quad 使用的各向同性平滑库仑摩擦。固定翼使用 $\mu_x\ll\mu_y$，得到自由滚转方向阻力较小、侧滑约束较强的简化机轮行为。

该正则化模型没有真正的静摩擦区：$v_x=v_y=0$ 时水平力为零，所以它不能在斜坡或持续侧向外力下实现严格无滑移约束。当前跑道固定为水平面，这一限制主要影响低速刹车、转向和强侧风停驻场景。

### 6. 单点载荷与质心合载荷

第 $i$ 个接触点的 NED 力为：

$$
F_i^n=F_{x,i}e_x^n+F_{y,i}e_y^n-N_ie_D
$$

EOM 接收 FRD 载荷，因此先旋转回 body frame：

$$
F_i^b=R_{bn}^TF_i^n
$$

接触点绕质心的力矩为：

$$
M_i^b=r_i^b\times F_i^b
$$

subsystem 最终输出：

$$
F_{ground}^b=\sum_{i=1}^{N_c}F_i^b,\qquad M_{ground}^b=\sum_{i=1}^{N_c}M_i^b
$$

若需要 IMU specific force，地面支持力属于真实非重力载荷，应与气动力和推进力一起除以质量；不能把它和重力一起排除。GTM、F-16 和 fr_quad 的顶层系统都遵循这一约定。

### 7. 接触计数

每点接触指示量为：

$$
c_i=\begin{cases}1,&\delta_i>0\\0,&\delta_i=0\end{cases}
$$

总接触数为：

$$
n_c=\sum_{i=1}^{N_c}c_i
$$

它适合判断 airborne、单主轮接地或全部轮载建立等事件，但不是连续可微的观测量，不应直接作为梯度优化的平滑代价。

## 静态支承初值的推导

`solve_static_ground_pose(config, weight)` 求解零 yaw、零速度条件下的 `[position_down, roll, pitch]`，使总法向力等于重量且滚转、俯仰接触力矩为零。它至少需要三个接触点，且接触点必须在水平平面内形成秩为 3 的支承几何。

### 线性化初值

令待求小姿态向量为：

$$
\eta=\begin{bmatrix}d&\phi&\theta\end{bmatrix}^T
$$

在 yaw 为零且 $\phi,\theta$ 很小时，第 $i$ 个接触点的 Down 坐标近似为：

$$
p_{D,i}\approx d+y_i\phi-x_i\theta+z_i
$$

于是：

$$
\delta_i\approx
\underbrace{\begin{bmatrix}1&y_i&-x_i\end{bmatrix}}_{B_i}\eta+z_i-d_g
$$

忽略阻尼、限幅和单边截断时，$N_i=k_i\delta_i$。定义：

$$
A=\begin{bmatrix}
1&\cdots&1\\
x_1&\cdots&x_{N_c}\\
y_1&\cdots&y_{N_c}
\end{bmatrix},\quad
B=\begin{bmatrix}B_1\\\vdots\\B_{N_c}\end{bmatrix},\quad
K=\operatorname{diag}(k_1,\ldots,k_{N_c})
$$

垂向力、俯仰力矩和滚转力矩平衡可以写成：

$$
AK\left(B\eta+z-d_g\mathbf{1}\right)=\begin{bmatrix}W&0&0\end{bmatrix}^T
$$

因此线性初值为：

$$
\eta_0=(AKB)^{-1}\left(\begin{bmatrix}W&0&0\end{bmatrix}^T-AK(z-d_g\mathbf{1})\right)
$$

这里的 $x/y$ 力矩方程符号可能整体相反，但目标均为零，不影响平衡解。求解器会检查线性估计的所有轮载为正且小于各自 `max_normal_force`；否则认为质心不在有效支承面内或配置无法承受静载，并立即报错。

### 完整姿态 Newton 修正

线性小角度只用于提供初猜。随后求解器使用 yaw=0 的完整 BODY→NED 矩阵：

$$
R_{bn}(\phi,\theta)=
\begin{bmatrix}
\cos\theta&\sin\phi\sin\theta&\cos\phi\sin\theta\\
0&\cos\phi&-\sin\phi\\
-\sin\theta&\sin\phi\cos\theta&\cos\phi\cos\theta
\end{bmatrix}
$$

对每个接触点重新计算穿透、弹簧法向力和 $r_i\times F_i$，并构造无量纲残差：

$$
r(\eta)=\begin{bmatrix}
(\sum_iN_i-W)/W\\
M_x/(WL)\\
M_y/(WL)
\end{bmatrix}
$$

$L=\max(\max_i\lVert r_i\rVert,1\ \mathrm{m})$ 用于统一力与力矩残差尺度。Jacobian 采用 $10^{-6}$ 有限差分，最多执行 20 次 Newton 更新；无穷范数残差小于 $10^{-10}$ 时返回结果。支承矩阵退化、Jacobian 奇异或迭代不收敛都会抛出明确 `ValueError`，不会静默返回近似姿态。

这一初始化只平衡重量和地面弹簧载荷，不包含发动机推力、气动力、风、旋转轮胎或控制器输出。若初始发动机已经产生升力或推力，第一步后不再是静态平衡，这是预期行为。

## 完整配置示例

```python
from fly_ruler_std.blocks.physics import GroundContactConfig, GroundContactPointConfig

ground_config = GroundContactConfig(
    enabled=True,
    ground_down=0.0,
    friction_velocity_scale=0.1,
    contacts=[
        GroundContactPointConfig(
            name="nose",
            point_body=[2.0, 0.0, 1.0],
            normal_stiffness=40_000.0,
            normal_damping=2_000.0,
            rolling_resistance_coefficient=0.02,
            lateral_friction_coefficient=0.5,
            max_normal_force=100_000.0,
        ),
        GroundContactPointConfig(
            name="main_left",
            point_body=[-1.0, -1.5, 1.0],
            normal_stiffness=80_000.0,
            normal_damping=4_000.0,
            rolling_resistance_coefficient=0.02,
            lateral_friction_coefficient=0.5,
            max_normal_force=150_000.0,
        ),
        GroundContactPointConfig(
            name="main_right",
            point_body=[-1.0, 1.5, 1.0],
            normal_stiffness=80_000.0,
            normal_damping=4_000.0,
            rolling_resistance_coefficient=0.02,
            lateral_friction_coefficient=0.5,
            max_normal_force=150_000.0,
        ),
    ],
)
```

在 `@fr.system` 中连接刚体状态和载荷：

```python
from typing import cast

import fly_ruler_core as fr
from fly_ruler_std.blocks.physics import GroundContact

ground = cast(fr.SubsystemHandle, GroundContact(ground_config, name="ground"))
eom.pos_ned_out >> ground.position
eom.vel_body_out >> ground.velocity_body
eom.DCM >> ground.dcm
eom.omega_body_out >> ground.omega_body

total_force_body = force_aero + force_engine + force_gravity + ground.force_body
total_moment_body = moment_aero + moment_engine + ground.moment_body
total_force_body >> eom.force_body
total_moment_body >> eom.moment_body

fr.export(
    ground_force_body=ground.force_body,
    ground_moment_body=ground.moment_body,
    ground_normal_forces=ground.normal_forces,
    ground_contact_count=ground.contact_count,
)
```

构造静态初值：

```python
import numpy as np
from fly_ruler_std.blocks.physics import solve_static_ground_pose

down, roll, pitch = solve_static_ground_pose(ground_config, weight=12_000.0)
roll_half = 0.5 * roll
pitch_half = 0.5 * pitch
quat = np.array(
    [
        np.cos(roll_half) * np.cos(pitch_half),
        np.sin(roll_half) * np.cos(pitch_half),
        np.cos(roll_half) * np.sin(pitch_half),
        -np.sin(roll_half) * np.sin(pitch_half),
    ]
)

x = model.x.build(
    {
        "Root.eom::pos_ned": [0.0, 0.0, down],
        "Root.eom::vel_body": [0.0, 0.0, 0.0],
        "Root.eom::quat": quat,
        "Root.eom::omega_body": [0.0, 0.0, 0.0],
    }
)
```

## 数值选择与稳定性

### 刚度与步长

接触弹簧引入高频模态。用单点等效质量 $m_{eff}$ 粗略估计，其固有频率为：

$$
\omega_n\approx\sqrt{\frac{k}{m_{eff}}}
$$

阻尼比近似为：

$$
\zeta\approx\frac{c}{2\sqrt{k m_{eff}}}
$$

实际 $m_{eff}$ 同时受整机质量、惯量和接触点力臂影响，上式只用于确定量级。提高 $k$ 会减小静态穿透 $\delta\approx N/k$，但也提高 $\omega_n$；显式 Euler/RK 积分必须相应减小 `dt`。若出现轮载交替撞击、法向力持续命中上限或姿态高频发散，应先减小步长，再检查刚度、阻尼和轮位，而不是继续提高 `max_normal_force`。

### 阻尼

`normal_damping` 只在压入阶段生效，因此它不是标准双向线性阻尼器。过小会产生明显回弹，过大会在首次接地时形成尖锐载荷并更容易触发法向力上限。着陆仿真应同时检查 `normal_forces`、`penetrations` 和积分步长，不能只根据位置轨迹调参。

### 摩擦正则化速度

较小的 `friction_velocity_scale` 更接近理想库仑摩擦，但零速附近斜率 $\mu N/v_\varepsilon$ 更大，使系统更 stiff、梯度更尖锐。较大的值更平滑，却会降低低速滚阻和侧向约束。它是数值与低速物理之间的折中，不是轮胎材料参数。

### 法向力上限

`max_normal_force` 用于限制极端穿透或不合理初值产生的数值载荷。它必须显著高于该接触点预期静载和着陆峰值；若总上限不足以支承重量，模型会继续穿透而无法建立平衡。初始化求解器会拒绝线性静载已经达到上限的配置。

## 后端、可微性与代数依赖

接触公式全部使用 Signal 算术和 `fr.math`，NumPy、CasADi 与 JAX 共享同一生成表达式，native/C++/PX4 目标复用 CasADi 编译结果。跑道切向轴使用 `smooth_norm`，摩擦使用 `friction_velocity_scale`，因此机体纵轴接近竖直和水平速度接近零时不会因归一化产生 NaN；`max`、`clip`、`if_else` 和接触计数仍使模型只在分段内部光滑。穿透边界和力上限不适合假设唯一 Jacobian，trim 或 gradient-based optimization 不应把工作点放在刚好接触、离地或载荷封顶的位置。

`GroundContact` 是直接馈通 subsystem，但它只读取 EOM 的状态派生输出，并把载荷反馈给 EOM 导数输入。只要刚体输出不直接依赖当前载荷输入，这条连接不是代数环。若用户自定义 EOM Block 让姿态、速度或位置输出直接依赖 `force_body`，当前 block 粒度编译器可能把这条反馈识别为代数环。

`enabled` 是构建期布尔量：

- 像 fr_quad 一样始终实例化 subsystem，再令 `enabled=False`，可以保持拓扑、参数和诊断布局稳定；穿透仍可观察，但载荷和计数为零。
- 像 GTM/F-16 一样仅在 `enabled=True` 时实例化 subsystem，可以让默认飞行参考模型完全不增加参数和输出布局。

## 三个模型中的使用方式

| 模型 | 接触点 | 默认行为 | 摩擦语义 | 参数来源 |
| --- | --- | --- | --- | --- |
| fr_quad | 4 个机脚 | subsystem 保留且默认启用 | $\mu_x=\mu_y$，各向同性滑橇摩擦 | 模型 TOML/配置 |
| fr_gtm | nose、main_left、main_right | 默认不实例化，`enable_ground=True` 时加入 | 低纵向滚阻、高侧向摩擦 | NASA GTM T2 数据及缩放规则 |
| fr_f16 | nose、main_left、main_right | 默认不实例化，`enable_ground=True` 时加入 | 低纵向滚阻、高侧向摩擦 | JSBSim F-16A 公开轮位与支柱参数 |

GTM/F-16 的 `build_ground_initial_state()` 还接受 `forward_speed_mps`、`altitude_agl_m` 和 `sink_rate_mps`，可分别构造静态滑跑与 touchdown 初值。对应示例：

```bash
cd models/fr_gtm
just -- example-ground --scenario takeoff --backend numpy
just -- example-ground --scenario touchdown --backend native

cd models/fr_f16
just -- example-ground --scenario takeoff --backend numpy
just -- example-ground --scenario touchdown --backend native
```

## 适用范围与限制

- 适合：水平硬跑道上的起飞滑跑、离地、无刹车滚跑、主轮/前轮接地顺序、着陆回弹、接触载荷对 EOM 和 IMU specific force 的影响。
- 需要谨慎：大步长、高刚度、触地瞬间梯度、低速强侧向约束、接触点接近法向力上限。
- 不适合：刹车和防滑控制、轮速动力学、前轮转向、轮胎侧偏角/松弛长度、软土、滑水、跑道坡度、甲板运动、地形网格、碰撞检测、起落架结构柔性和收放机构。
- 当前没有静摩擦互补约束，因此“停在外力下绝对不滑”不是模型保证。
- 当前没有事件定位；接触发生在固定步长积分采样内，着陆峰值精度依赖 `dt`。

## 相关页面

- [RigidBody6DOFQuaternion 与 RigidBody6DOFMatrix](/guide/blocks/physics/rigid-body-6dof)
- [ConstantGravity](/guide/blocks/physics/constant-gravity)
- [建模坐标与单位约定](/guide/conventions)
- [fr_quad](/guide/models/fr-quad)
- [fr_gtm](/guide/models/fr-gtm)
- [fr_f16](/guide/models/fr-f16)
