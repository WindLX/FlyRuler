# Wind

## Description

Wind 类 Block 提供稳态风、风切变和随机湍流建模能力。它们可以直接为气动、导航或飞行动力学主模型提供外界扰动输入。

## Available Blocks

| Block | 用途 |
| --- | --- |
| [WindShear](/std/blocks/wind-shear) | 基于 MIL-F-8785C 的风切变系数 |
| [SteadyWind](/std/blocks/steady-wind) | 稳态风速向量生成 |
| [DrydenTurbulence](/std/blocks/dryden-turbulence) | Dryden 随机湍流模型 |

## Typical Use

- 机场起降场景的低空风切变建模
- 给刚体模型叠加稳态背景风和阵风
- 对控制律进行鲁棒性与扰动响应验证

## Related Categories

- [Physics](/std/blocks/physics)
- [coordinates](/std/libs/coordinates)
