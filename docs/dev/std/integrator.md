# 积分器与流形状态

积分器负责将 Block 计算的连续状态速度推进到下一时刻。对普通欧氏状态，速度就是 `x_dot`；对 `SO3` 状态，速度是切空间角速度，状态本身以 unit quaternion 存储。

## 可用积分器

| 积分器                      | 阶数 | Butcher 阶段 | 特点                                          |
| --------------------------- | ---- | ------------ | --------------------------------------------- |
| `EulerIntegrator`           | 1 阶 | 1            | 最简单，适合快速原型（`ODE1Integrator` 别名） |
| `MidpointIntegrator`        | 2 阶 | 2            | RK2 中点法，精度/效率平衡                     |
| `HeunIntegrator`            | 2 阶 | 2            | 显式梯形法（`ODE2Integrator` 别名）           |
| `BogackiShampineIntegrator` | 3 阶 | 4            | 三阶 RK，`ODE3Integrator` 别名                |
| `RK4Integrator`             | 4 阶 | 4            | 经典四阶 Runge-Kutta（`ODE4Integrator` 别名） |
| `DormandPrince5Integrator`  | 5 阶 | 7            | DOPRI5，`ODE5Integrator` 别名                 |
| `DormandPrince8Integrator`  | 8 阶 | 12           | DOP853，`ODE8Integrator` 别名                 |

## 积分器选择

```python
from fly_ruler_core import Compiler, CompilerSpec
from fly_ruler_std.integrator import RK4Integrator

model = Compiler(CompilerSpec(integrator_cls=RK4Integrator, dt=0.01)).compile(system)
```

| 场景               | 推荐                        |
| ------------------ | --------------------------- |
| 控制律快速原型     | `EulerIntegrator`           |
| 一般飞行动力学     | `RK4Integrator`             |
| 精度/速度折中      | `MidpointIntegrator`        |
| 需要二阶且稳定输出 | `HeunIntegrator`            |
| 需要三阶、步长较小 | `BogackiShampineIntegrator` |
| 需要五阶高精度     | `DormandPrince5Integrator`  |
| 需要八阶极高精度   | `DormandPrince8Integrator`  |

积分器也可通过字符串工厂创建：

```python
from fly_ruler_std.integrator import create_integrator

integrator = create_integrator("rk4", backend, dt, manifold_indices_plan)
# 支持的字符串: euler/ode1, midpoint, rk4/ode4,
#               heun/ode2, bogacki_shampine/ode3,
#               dormand_prince5/dopri5/ode5, dormand_prince8/dop853/ode8
```

## SO3 流形积分

FlyRuler v1 公开支持 `Euclidean` 和 `SO3` 两类连续状态。

`SO3` 状态使用 `dim=(4,)` 的 unit quaternion `[w, x, y, z]` 存储，但 `compute_derivatives()` 应返回 3 维 body/right-trivialized angular velocity：

```python
bd.declare_state("quat", dim=(4,), manifold="SO3")

def compute_derivatives(...):
    return SymbolGroup(quat=omega_body)  # shape=(3,)
```

当状态包含 `SO3` 时，积分器自动在群上推进：

$$q_{next} = q \otimes \exp(\Delta\theta)$$

Euler 使用 Lie Euler；RK4 使用 Runge-Kutta-Munthe-Kaas 形式。最后的 quaternion normalize 只是数值卫生，不是主要积分机制。

## 数学语义

FlyRuler 把连续状态分成两层语义：

- **存储空间**：运行时扁平向量 `x` 中实际保存的数值。
- **切空间速度**：`compute_derivatives()` 返回、积分器真正积分的速度。

欧氏状态两者维度相同。如果 `pos` 是 3 维欧氏状态，那么

$$
x = p \in \mathbb{R}^3,\qquad \dot{x} = \dot{p} \in \mathbb{R}^3
$$

`SO3` 状态不同。它的存储表示是 unit quaternion：

$$
q = [q_w, q_x, q_y, q_z] \in \mathbb{H},\qquad \lVert q\rVert = 1
$$

但它的速度不是 4 维 quaternion derivative，而是李代数中的 3 维角速度：

$$
\omega \in \mathfrak{so}(3) \simeq \mathbb{R}^3
$$

FlyRuler v1 采用 **body/right-trivialized** 约定，也就是姿态按右乘增量推进：

$$
q_{k+1}=q_k \otimes \operatorname{Exp}(\phi)
$$

其中 $\phi$ 是一个旋转向量，单位是 rad。对 Lie Euler，$\phi=h\omega(t_k,q_k)$。

这意味着 Block 作者应该返回物理上自然的 `omega_body`，而不是手写
`Quaternion.derivative(q, omega)`。`quat` 是 SO3 的存储表示；`SO3` 才是状态的几何语义。

## 指数映射

积分器需要把切空间旋转向量 $\phi\in\mathbb{R}^3$ 映射成 quaternion 增量。设

$$
\theta=\lVert\phi\rVert
$$

则 SO3 的 quaternion 指数映射写成：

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

实现中会在分母加入很小的 epsilon，以便同一表达式能同时服务 NumPy、CasADi 等后端。

## 为什么不是“积分后归一化”

旧式 quaternion 处理常见做法是：

$$
\dot{q}=\frac{1}{2}q\otimes[0,\omega]
$$

然后用普通 RK 积分 4 维 $q$，最后做

$$
q \leftarrow \frac{q}{\lVert q\rVert}
$$

这种方法能把数值重新拉回单位球面，但积分过程本身是在 4 维欧氏坐标里发生的。归一化是事后投影，不表达 SO3 群乘法，也不能清晰区分“状态表示”和“状态速度”。

FlyRuler 的设计是：

- Block 返回 $\omega\in\mathbb{R}^3$。
- 积分器在 $\mathfrak{so}(3)$ 中组合 stage 增量。
- 最后通过 $q\otimes\operatorname{Exp}(\phi)$ 更新姿态。
- normalize 只用于消除浮点误差，不承担几何修正职责。

这样用户面对的是刚体动力学中的角速度语义，而不是 quaternion 坐标微分语义。

## RKMK 原理

普通显式 Runge-Kutta 方法在向量空间中工作。给定 Butcher tableau：

$$
\begin{aligned}
k_i &= f\left(t_n+c_i h,\ x_n+h\sum_{j<i}a_{ij}k_j\right)\\
x_{n+1} &= x_n+h\sum_i b_i k_i
\end{aligned}
$$

但 `SO3` 不是向量空间，不能把 quaternion 当作普通坐标随意相加。Runge-Kutta-Munthe-Kaas (RKMK) 的核心思想是：在每个 step 内使用李代数局部坐标 $\eta$ 表示群上的位移。

对右乘 SO3 更新，stage 状态写作：

$$
q_i = q_n \otimes \operatorname{Exp}(\eta_i)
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

再一次性更新：

$$
q_{n+1}=q_n\otimes\operatorname{Exp}(\eta_{n+1})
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

这个修正项解释了为什么 RKMK 不是简单地“在 stage 上右乘 Exp，然后把角速度加起来”。stage 角速度需要先放回同一个局部坐标系，RK 的线性组合才有正确含义。

## 阶数与方法对应

如果模型没有 SO3 状态，所有积分器就是标准显式 RK 方法。

如果模型包含 SO3 状态：

| 方法                         | SO3 行为                                  |
| ---------------------------- | ----------------------------------------- |
| `EulerIntegrator` / `ODE1`    | Lie Euler                                 |
| `MidpointIntegrator`          | 二阶 RKMK midpoint                        |
| `HeunIntegrator` / `ODE2`     | 二阶 RKMK explicit trapezoid              |
| `BogackiShampineIntegrator`   | 三阶 tableau 的 RKMK 版本                 |
| `RK4Integrator` / `ODE4`      | 经典 RK4 tableau 的 RKMK4                 |
| `DormandPrince5Integrator`    | 固定步 DOPRI5 tableau 的 RKMK 版本        |
| `DormandPrince8Integrator`    | 固定步 DOP853-style tableau 的 RKMK 版本  |

高阶方法仍然要求动力学足够光滑，且时间步长相对角速度变化足够小。RKMK 保证姿态更新发生在群上，但不会自动解决模型刚性、输入不连续或采样步长过大的问题。

## 积分器与 `discrete_fn` 的协作流程

积分器本身仅负责数值积分（RK/RKMK），不参与 Block 执行。完整的离散步进由 `CompiledModel.discrete_fn` 编排：

```
discrete_fn(t, x, xd, u, p):
    1. 将 continuous_fn 适配为紧凑向量场 ode_fn(t, x) -> x_dot
       （捕获 xd, u, p 作为闭包自由变量）
    2. 调用 integrator.step(t, x, ode_fn) → x_next
       —— 积分器在此内部多次调用 ode_fn 完成 RK/RKMK 阶段
    3. 调用 constrain_fn(t, x_next, xd, u, p) → x_next
       —— 施加 Block 自定义状态约束（如限幅）
    4. 调用 continuous_fn(t, x, xd, u, p) → (_, xd_next, y, monitor)
       —— 获取当前步的输出、离散状态更新与探针值
    5. 返回 (x_next, xd_next, y, monitor)
```

其中步骤 2 的积分器内部（以 RKMK 为例）：

```
integrator.step(t, x, ode_fn):
    for each RK stage i:
        eta_i = dt * sum(a[i, j] * K_j)          # 组合之前阶段的 algebra 增量
        x_stage = apply_tangent_increment(x, eta_i)  # Euclidean: 加法; SO3: q * Exp(phi)
        raw_k_i = ode_fn(t + c[i] * dt, x_stage) # 在群上评估向量场
        K_i = transform_stage_tangent(eta_i, raw_k_i)  # SO3: 通过 dexp^{-1} 拉回

    eta_next = dt * sum(b[i] * K_i)
    x_next = apply_tangent_increment(x, eta_next)
    x_next = normalize_so3_states(x_next)         # 数值卫生，非积分机制
    return x_next
```

关键分工：
- `continuous_fn` 负责 Phase 1/2 执行（state-dep 输出透传 + input-dep 输出/导数/离散更新）。
- `integrator.step()` 仅负责数值状态推进，签名是紧凑的 `(t, x, ode_fn) -> x_next`。
- `discrete_fn` 负责编排上述两者 + 约束 + 输出组装。

## 相关页面

- [编译器](/dev/core/compiler)
- [Block 开发](/dev/std/block-dev)
