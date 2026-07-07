# Wind

风场类 Block 提供从稳态风、风切变到随机湍流的外界扰动模型。稳态风和风向由 `SteadyWind` 负责，风切变由 `WindShear` 负责，`DrydenTurbulence` 只负责标准 Dryden 阵风滤波。

## Block 列表

| $\mathrm{Block}$                                               | 核心功能                                        |
| --------------------------------------------------- | ----------------------------------------------- |
| [SteadyWind](/guide/blocks/wind/steady-wind)             | 从风速/风向构造 NED 风向量，变换到 BODY 系      |
| [WindShear](/guide/blocks/wind/wind-shear)               | MIL-F-8785C 风切变系数，按离地高度缩放风速      |
| [DrydenTurbulence](/guide/blocks/wind/dryden-turbulence) | Dryden 随机湍流模型，输出机体系阵风速度和角速率 |

## 典型级联

```text
WindShear ──→ shear_factor ──→ SteadyWind ──→ steady_wind (BODY)
                                                   ↓
DrydenTurbulence ──→ gust_vel_body, gust_omega_body ──→ (合并到气动模型输入)
```

三个 Block 的输出均在 BODY 坐标系，可直接叠加到 `RigidBody6DOF` 的力/力矩输入或气动计算中。

## 相关页面

- [Physics](/guide/blocks/physics/)
- [coordinates](/guide/libs/coordinates)
