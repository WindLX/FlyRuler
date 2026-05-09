# design

控制器设计与综合：LQR、极点配置、Riccati/Lyapunov 方程、连续-离散转换。

## LQR

```python
K, P = lqr(A, B, Q, R, N=None)
```

求解连续时间线性二次型调节器：

$$\min_u \int_0^\infty (x^T Q x + u^T R u + 2x^T N u) \, dt$$

返回：

| 返回值 | 说明                                   |
| ------ | -------------------------------------- |
| `K`    | 最优反馈增益 $K = R^{-1}(B^T P + N^T)$ |
| `P`    | Riccati 方程解                         |

## 极点配置

| 函数                 | 适用          | 算法            |
| -------------------- | ------------- | --------------- |
| `place(A, B, poles)` | 多输入系统    | $\mathrm{Kautsky-Nichols}$ |
| `acker(A, B, poles)` | 仅单输入 SISO | Ackermann 公式  |

## Riccati 与 Lyapunov 方程

| 函数                                       | 方程                                                               |
| ------------------------------------------ | ------------------------------------------------------------------ |
| `solve_continuous_are(A, B, Q, R, N=None)` | 连续代数 Riccati：$A^T P + PA - (PB+N)R^{-1}(B^T P + N^T) + Q = 0$ |
| `solve_continuous_lyapunov(A, Q)`          | 连续 Lyapunov：$AP + PA^T + Q = 0$                                 |
| `solve_discrete_lyapunov(A, Q)`            | 离散 Lyapunov                                                      |

## 连续/离散转换

| 函数                          | 说明                    |
| ----------------------------- | ----------------------- |
| `c2d(A, B, dt, method='zoh')` | 连续 → 离散（零阶保持） |
| `d2c(A, B, dt)`               | 离散 → 连续             |

## 示例

```python
from fly_ruler_std.libs.linear_system import lqr, c2d, place

# LQR
K, _ = lqr(A, B, Q, R)

# 极点配置
K_place = place(A, B, [-2.0, -3.0])

# 离散化
Ad, Bd = c2d(A, B, dt=0.01)
```

## 相关页面

- [analysis](/guide/libs/linear_system/analysis)
- [StateSpace](/guide/blocks/continuous-systems/state-space)
