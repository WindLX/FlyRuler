# 可微建模与奇异点

FlyRuler 的 NumPy、CasADi 和 JAX backend 共享同一 SystemIR，但“表达式能计算”不等于“表达式在该点具有有限且唯一的导数”。梯度优化、trim 和 linearize 尤其需要区分数值奇异、坐标奇异与真实非光滑物理。

## 三类边界

| 类型 | 例子 | 处理方式 |
| --- | --- | --- |
| 可消除的数值奇异 | `sqrt(sum(v²))` 在 `v=0` 的导数、零分母、`norm(v)+epsilon` | 使用具有物理尺度的 regularized 运算 |
| 不可消除的坐标奇异 | Euler pitch 为 ±π/2、`atan2(0,0)`、零水平速度时的 heading | 换用 quaternion、DCM、方向向量或限制有效域 |
| 真实非光滑物理 | 接触启闭、执行器限幅、轮胎力上限、标准分段模型 | 保留精确分段，不在切换面假设唯一 Jacobian |

`sin` 和 `cos` 在有限输入上是光滑的；危险通常来自 `tan` 的极点、`asin/acos` 的端点、`atan2` 的原点、零点 `sqrt/norm`、奇异矩阵求逆以及 `abs/max/min/clip` 的切换面。JAX `where` 会构造两侧表达式，CasADi 也会保留符号分支，因此 inactive branch 中出现除零或零点范数仍可能污染导数。

## Regularized `fr.math`

core 保留精确 `abs/norm/sqrt/clip/atan2`，并提供显式平滑原语：

```python
speed = fr.math.smooth_norm(velocity, epsilon=1.0e-3)
drag = velocity * fr.math.smooth_abs(velocity, epsilon=1.0e-3)
positive = fr.math.smooth_positive(load, epsilon=1.0)
limited = fr.math.smooth_clip(command, -1.0, 1.0, epsilon=1.0e-3)
ratio = fr.math.regularized_divide(numerator, denominator, epsilon=1.0e-3)
root = fr.math.smooth_sqrt(radicand, epsilon=1.0e-6)
```

令 $\varepsilon>0$：

$$
\begin{aligned}
\operatorname{smooth\_abs}(x)&=\sqrt{x^2+\varepsilon^2},\\
\operatorname{smooth\_norm}(x)&=\sqrt{\sum_i x_i^2+\varepsilon^2},\\
\operatorname{smooth\_positive}(x)&=\frac{x+\sqrt{x^2+\varepsilon^2}}{2},\\
\operatorname{regularized\_divide}(a,b)&=\frac{ab}{b^2+\varepsilon^2}.
\end{aligned}
$$

`smooth_clip(x,lo,hi)` 由两个 `smooth_positive` 组成，`smooth_sqrt(x)` 对 `smooth_positive(x)` 开方。`epsilon` 是正且有限的编译期标量，并与被正则化量使用相同单位；它表达模型分辨率或有效速度/长度尺度，不是可在任何公式后追加的无量纲常数。

## 选择精确还是平滑

- 观测、仿真和协议边界需要真实饱和时使用 `clip/max/min`。
- 优化代价或经验阻力在零点需要连续梯度时使用 `smooth_*`。
- 不要用 regularization 隐藏非法状态。零 quaternion 没有姿态含义，奇异 inertia 也不应通过 epsilon 伪造逆矩阵。
- 不提供 `safe_atan2`。角度绕原点没有全局连续图；零速时应输出水平方向向量，姿态优化应使用 quaternion/DCM。

## std 的约定

`body_vel_to_aero()` 保持精确 FRD 气动角定义；`body_vel_to_aero_regularized(..., speed_epsilon=1e-3)` 面向固定翼前向飞行，在零速附近给出有限 TAS、alpha、beta 导数，但不表示反向飞行。`horizontal_velocity_direction()` 在零水平速度时趋向零向量，适合作为连续优化量。

Dryden 使用 `minimum_airspeed` 与 `minimum_scale_length` 保护成形滤波器的时间常数和分数次幂。大气模型在支持域内直接使用严格为正的温度和密度；GroundContact 只正则化跑道切向方向与摩擦速度，接触启闭和载荷上限仍是硬边界。

## 求解与检查

TrimSolver 会在调用 NLP solver 前检查初值处 objective、constraints、gradient 和 constraint Jacobian；LinearizationSolver 会检查操作点输出、状态导数和 `A/B/C/D`。非有限值会带完整变量路径报错。该检查只能定位当前操作点，不能保证求解器经过的整个区域都远离奇异面。

建议回归至少覆盖：标称点的值、零速/小量点的一阶导数、需要二阶优化时的 Hessian、CasADi/JAX 一致性，以及硬接触或饱和切换面两侧的分段行为。不要在恰好 touchdown、限幅端点或 Euler gimbal lock 上定义线性模型。

Controller 需要 Plant 当前局部导数时，可在组合系统中使用 `fr.jacobian(output=..., wrt=...)`。该 API 对 SO3 自动使用 3 维右平凡化切空间，但不会让接触、饱和或坐标奇异点变得可微，也不会隐藏 Controller 与当前 operating point 之间的代数环。详见 [System 级自动流形 Jacobian](/guide/system-jacobian)。

相关页面：[系统搭建](/guide/system-building)、[System Jacobian](/guide/system-jacobian)、[coordinates](/guide/libs/coordinates)、[rotation](/guide/libs/rotation)、[TrimSolver](/guide/runtime/trim-solver)、[LinearizationSolver](/guide/runtime/linearization-solver)。
