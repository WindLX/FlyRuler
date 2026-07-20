# 积分器与流形状态

积分器负责将 Block 计算的连续状态速度推进到下一时刻。对普通欧氏状态，速度就是 `x_dot`；对 `SO3` 状态，速度是切空间角速度，状态可使用 unit quaternion 或 rotation matrix 存储。

FlyRuler 的积分策略已从运行时分派类迁移为 codegen 内联：Butcher tableau 在 `fly_ruler_core.integrator.tableau` 中定义，CodeGen 后端在生成 `discrete_fn` 时通过 Jinja2 模板（`discrete_fn.jinja2` / `discrete_fn_scan.jinja2`）将积分循环直接内联到生成的 Python 函数中。

## 可用积分器

| 积分器            | 阶数 | Butcher 阶段 | 别名                       |
| ----------------- | ---- | ------------ | -------------------------- |
| `Euler`           | 1 阶 | 1            | `ode1`、`euler`            |
| `Midpoint`        | 2 阶 | 2            | `midpoint`                 |
| `Heun`            | 2 阶 | 2            | `ode2`、`heun`             |
| `BogackiShampine` | 3 阶 | 4            | `ode3`、`bogacki_shampine` |
| `RK4`             | 4 阶 | 4            | `ode4`、`rk4`              |
| `DormandPrince5`  | 5 阶 | 7            | `ode5`、`dopri5`           |
| `DormandPrince8`  | 8 阶 | 12           | `ode8`、`dop853`           |

所有积分器均为**固定步长显式**方法。无变步长或隐式积分器。

Butcher tableau 通过 `fly_ruler_core` 中的 `ButcherTableau` 和 `get_tableau` 查询：

```python
from fly_ruler_core import ButcherTableau, get_tableau

tableau = get_tableau("rk4")
print(tableau.order)  # 4
```

## 积分器选择

```python
from fly_ruler_core import Compiler, CompilerSpec

model = Compiler(
    CompilerSpec(backend=fr.backends.numpy, integrator="rk4", dt=0.01)
).compile(builder)
```

`CompilerSpec.integrator` 接受字符串名称（如 `"euler"`、`"rk4"`、`"dop853"`）；`None` 与未设置都选择 Euler。`discrete_fn` 始终推进一个 `dt`，core 不提供隐式多步 rollout。

| 场景               | 推荐               |
| ------------------ | ------------------ |
| 控制律快速原型     | `euler`            |
| 一般飞行动力学     | `rk4`              |
| 精度/速度折中      | `midpoint`         |
| 需要二阶且稳定输出 | `heun`             |
| 需要三阶、步长较小 | `bogacki_shampine` |
| 需要五阶高精度     | `dormand_prince5`  |
| 需要八阶极高精度   | `dormand_prince8`  |

旧版中通过 `from fly_ruler_std.integrator import RK4Integrator` 传递积分器类和 `create_integrator()` 工厂的用法已被删除。运行时积分器类（8 个文件，844 行）已由 codegen 内联替代，详情见 [编译器](/dev/core/compiler)。

## SO3 流形积分

FlyRuler v1 公开支持 `Euclidean` 和 `SO3` 两类连续状态。

`SO3` 状态的存储表示由 shape 决定：`dim=(4,)` 是 unit quaternion `[w, x, y, z]`，`dim=(3, 3)` 是 row-major rotation matrix。两者的 `continuous_fn` 都返回 3 维 body/right-trivialized angular velocity：

```python
quat = fr.state("quat", dim=(4,), manifold="SO3")
rotation_matrix = fr.state("rotation_matrix", dim=(3, 3), manifold="SO3")
fr.dynamics({quat: omega_body, rotation_matrix: omega_body})
```

通过 `CompilerSpec.so3_integrator` 选择 SO3 更新策略：

```python
spec = CompilerSpec(
    backend=fr.backends.numpy,
    integrator="rk4",
    so3_integrator="rkmk",  # 默认；也可选 "projected"
    dt=0.01,
)
```

`"rkmk"` 是默认的几何一致策略。CodeGen 在 `discrete_fn` 中按存储表示内联 RKMK 更新逻辑：

$$q_{next} = q \otimes \exp(\Delta\theta)$$

$$R_{next} = R\operatorname{Exp}([\Delta\theta]_\times)$$

Euler 使用 Lie Euler；RK4 使用 Runge-Kutta-Munthe-Kaas 形式。最后的 quaternion normalize 只是数值卫生，不是主要积分机制。

`"projected"` 对 quaternion 将 3 维切空间角速度转换为 quaternion derivative，按普通 Butcher tableau 更新后 normalize；对 rotation matrix 使用 `R + R[phi]×` 欧氏更新，再以无数据相关 Python 分支的 modified Gram–Schmidt 重建右手正交基。它适合优先速度或传统投影行为的场景；长步长或高角速度时的几何精度通常弱于 RKMK。两种表示都要求 Block 继续输出 3 维 tangent derivative。

## 数学语义

FlyRuler 把连续状态分成两层语义：

- **存储空间**：运行时扁平向量 `x` 中实际保存的数值。
- **切空间速度**：`fr.dynamics({state: expr})` 声明的、积分器真正积分的速度。

欧氏状态两者维度相同。如果 `pos` 是 3 维欧氏状态，那么

$$
x = p \in \mathbb{R}^3,\qquad \dot{x} = \dot{p} \in \mathbb{R}^3
$$

`SO3` 状态不同。它可以使用 unit quaternion 或 rotation matrix 存储：

$$
q = [q_w, q_x, q_y, q_z] \in \mathbb{H},\qquad \lVert q\rVert = 1
$$

$$
R \in \mathbb{R}^{3\times3},\qquad R^TR=I,\qquad \det R=1
$$

但它的速度不是 4 维 quaternion derivative，而是李代数中的 3 维角速度：

$$
\omega \in \mathfrak{so}(3) \simeq \mathbb{R}^3
$$

FlyRuler v1 采用 **body/right-trivialized** 约定，也就是姿态按右乘增量推进：

$$
q_{k+1}=q_k \otimes \operatorname{Exp}(\phi)
$$

rotation matrix 使用同一右乘约定：$R_{k+1}=R_k\operatorname{Exp}([\phi]_\times)$。

::: warning Trim 与 Linearize
当前 solver 直接对 storage vector 求导，不会自动把 quaternion/rotation matrix 换成 3 维局部扰动坐标。姿态状态的 `xdot` 仍是 3 维 tangent，所以线性化姿态子块可为 `3×4` 或 `3×9`；用户还必须给 trim 提供合法的 SO3 初始 storage。
:::

其中 $\phi$ 是一个旋转向量，单位是 rad。对 Lie Euler，$\phi=h\omega(t_k,q_k)$。

这意味着 Block 作者应该返回物理上自然的 `omega_body`，而不是手写 `Quaternion.derivative(q, omega)`。

## 指数映射

积分器需要把切空间旋转向量 $\phi\in\mathbb{R}^3$ 映射成与 storage representation 对应的群增量。设

$$
\theta=\lVert\phi\rVert
$$

quaternion 增量为：

$$
\operatorname{Exp}(\phi)=
\begin{bmatrix}
\cos(\theta/2)\\
\frac{\sin(\theta/2)}{\theta}\phi
\end{bmatrix}
$$

当 $\theta \to 0$ 时，上式按极限理解：

$$
\frac{\sin(\theta/2)}{\theta}\to\frac{1}{2}
$$

rotation-matrix 增量使用 Rodrigues 公式：

$$
\operatorname{Exp}_R(\phi)=I+\frac{\sin\theta}{\theta}[\phi]_\times+\frac{1-\cos\theta}{\theta^2}[\phi]_\times^2
$$

实现使用安全分母和 backend `where` / `if_else` 表达小角度极限，不在生成代码中引入数据相关 Python 分支，因此 NumPy、CasADi 和 JAX 共用同一算法语义。

## 投影策略与 RKMK 的取舍

`"projected"` 在所选 storage coordinates 中执行普通显式 RK，再投影回 SO3。quaternion 表示先使用

$$
\dot{q}=\frac{1}{2}q\otimes[0,\omega]
$$

然后用普通 RK 积分 4 维 $q$，最后做

$$
q \leftarrow \frac{q}{\lVert q\rVert}
$$

rotation-matrix 表示则用切空间增量形成欧氏候选值

$$
R_{euler}=R+R[\phi]_\times
$$

然后以 modified Gram–Schmidt 重构两个正交列，并用叉积得到第三列，从而恢复右手正交矩阵。该方法要求初始矩阵合法或接近合法 SO3；退化矩阵不会获得静默 fallback。

投影方法能把数值重新拉回约束集合，但中间 stage 仍在 4 维或 9 维 storage coordinates 中推进。它实现简单、通常较快，也与传统“欧氏积分 + 约束投影”仿真一致；长步长或高角速度时的几何精度通常弱于 RKMK。

默认 `"rkmk"` 的设计是：

- Block 返回 $\omega\in\mathbb{R}^3$。
- CodeGen 内联的积分循环在 $\mathfrak{so}(3)$ 中组合 stage 增量。
- 最后通过 representation-specific group product 更新姿态：$q\otimes\operatorname{Exp}_q(\phi)$ 或 $R\operatorname{Exp}_R(\phi)$。
- quaternion normalize 只用于消除浮点误差；rotation matrix 的 RKMK 路径直接保持群结构。

## RKMK 原理

普通显式 Runge-Kutta 方法在向量空间中工作。给定 Butcher tableau：

$$
\begin{aligned}
k_i &= f\left(t_n+c_i h,\ x_n+h\sum_{j<i}a_{ij}k_j\right)\\
x_{n+1} &= x_n+h\sum_i b_i k_i
\end{aligned}
$$

但 `SO3` 不是向量空间，不能把 quaternion 或 rotation matrix 当作普通坐标随意相加。Runge-Kutta-Munthe-Kaas (RKMK) 的核心思想是：在每个 step 内使用李代数局部坐标 $\eta$ 表示群上的位移。

对右乘 SO3 更新，quaternion stage 状态写作：

$$
q_i = q_n \otimes \operatorname{Exp}(\eta_i)
$$

rotation-matrix stage 使用完全相同的局部坐标：

$$
R_i=R_n\operatorname{Exp}_R(\eta_i)
$$

其中

$$
\eta_i = h\sum_{j<i}a_{ij}K_j
$$

在 stage 姿态 $q_i$ 上评估 Block 的连续动力学，得到原始角速度：

$$
\omega_i = f_\omega(t_n+c_i h,\ q_i)
$$

为了让这些 stage 能被同一个 RK tableau 线性组合，需要把 $\omega_i$ 拉回到 step 起点的李代数局部坐标。这个变换是指数映射微分的逆：

$$
K_i = \operatorname{dexp}_{\eta_i}^{-1}(\omega_i)
$$

最后得到整个 step 的 algebra 增量：

$$
\eta_{n+1}=h\sum_i b_iK_i
$$

再一次性按 representation 更新：

$$
q_{n+1}=q_n\otimes\operatorname{Exp}(\eta_{n+1})
$$

或

$$
R_{n+1}=R_n\operatorname{Exp}_R(\eta_{n+1})
$$

欧氏状态仍然按普通 RK stage 相加；混合系统中，欧氏状态和 SO3 状态共享同一个 stage 时间点和同一个 tableau。

## SO3 的 dexp 逆

对 SO3，FlyRuler 使用闭式的 $\operatorname{dexp}^{-1}$：

$$
\operatorname{dexp}_{\phi}^{-1}(\omega)
=
\omega
-\frac{1}{2}\phi\times\omega
+c(\theta)\,\phi\times(\phi\times\omega)
$$

其中

$$
\theta=\lVert\phi\rVert
$$

非零附近的系数为：

$$
c(\theta)=\frac{1}{\theta^2}
-\frac{1+\cos\theta}{2\theta\sin\theta}
$$

实现里使用等价的 half-angle 形式：

$$
c(\theta)=\frac{1}{\theta^2}
-\frac{1}{2\theta}\cot(\theta/2)
$$

当 $\theta$ 很小时使用级数极限：

$$
c(\theta)\to\frac{1}{12}
$$

## 阶数与方法对应

如果模型没有 SO3 状态，所有积分器就是标准显式 RK 方法。

如果模型包含 SO3 状态且 `so3_integrator="rkmk"`：

| 方法               | SO3 行为                                 |
| ------------------ | ---------------------------------------- |
| `euler`            | Lie Euler                                |
| `midpoint`         | 二阶 RKMK midpoint                       |
| `heun`             | 二阶 RKMK explicit trapezoid             |
| `bogacki_shampine` | 三阶 tableau 的 RKMK 版本                |
| `rk4`              | 经典 RK4 tableau 的 RKMK4                |
| `dormand_prince5`  | 固定步 DOPRI5 tableau 的 RKMK 版本       |
| `dormand_prince8`  | 固定步 DOP853-style tableau 的 RKMK 版本 |

## 积分器与 `discrete_fn` 的协作流程

积分循环由 CodeGen 直接内联到 `discrete_fn` 中，不再通过运行时分派的 `integrator.step()`。

```text
discrete_fn(t, x, xd, u, p):
    1. 在生成的代码中内联 RK 循环和所选 SO3 策略：
       for each step:
           iterate through Butcher tableau stages
           call continuous_fn（RKMK 在群上评估并使用 SO3 dexp^{-1}；projected 在 storage coordinates 中评估）
           apply RK update（Euclidean: 加法；RKMK: representation-specific group product；projected: 欧氏更新后投影）
    2. 每步结束后调用 constrain_fn → x_normalized
    3. 组装当前步的输出 y 和 effects
    4. 返回 (x_next, xd_next, y, effects)
```

关键分工：

- `continuous_fn` 负责 Phase 1/2 执行（state-dep 输出透传 + input-dep 输出/导数/离散更新）。
- CodeGen 内联的 RK 循环与所选 SO3 策略仅负责数值状态推进。
- `discrete_fn` 负责编排上述两部分 + 约束 + 输出组装。

## 相关页面

- [编译器](/dev/core/compiler)
- [Block 开发](/dev/std/block-dev)
