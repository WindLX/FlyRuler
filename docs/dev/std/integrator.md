# 积分器与流形约束

积分器负责将 Block 计算的连续状态导数推进到下一时刻，并在推进后施加流形约束。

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

## 流形约束 (Manifold Projection)

某些状态属于流形（manifold），每步后需要投影回流形上。当前实现：

### Quaternion Manifold

四元数必须保持 `||q|| = 1`。积分器在每步后对标记为 `Manifold.QUATERNION` 的状态执行归一化：

$$q \leftarrow \frac{q}{||q||}$$

这保证了即使经过多步累积误差，姿态四元数始终在单位球面上。

### 扩展流形

要添加新的流形类型（如 SO(3)、SE(3)）：

1. 在 `Manifold` 枚举中添加新类型
2. 在积分器中实现对应的投影函数
3. Block 的 `declare_state` 中指定 `manifold=Manifold.NEW_TYPE`

## 积分器内部流程

```
step(t, x, xd, u, p):
    1. Phase 1: 恢复 state-dependent 输出（自动透传 + compute_state_dep_outputs）
    2. Phase 2: 按拓扑顺序计算 input-dep 输出、导数和离散更新
       → compute_input_dep_outputs, compute_derivatives, compute_next_step
    3. 按积分方法推进 x → x_next
    4. 调用 constrain_continuous_states() 施加 Block 自定义约束
    5. 执行流形投影（如四元数归一化）
    6. 返回 (x_next, xd_next, y, monitor)
```

## 相关页面

- [编译器](/dev/core/compiler)
- [Block 开发](/dev/std/block-dev)
