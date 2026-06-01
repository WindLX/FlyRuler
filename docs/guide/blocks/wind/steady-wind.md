# SteadyWind

将给定风速和风向转换为机体系稳态风向量，可选叠加风切变系数。

## 端口

### 输入

| 名称                | 维度 | 单位                       | 说明                                 |
| ------------------- | ---- | -------------------------- | ------------------------------------ |
| `quat`              | (4,) | —                          | Body→NED 四元数                      |
| `wind_speed`        | (1,) | $\mathrm{m} / \mathrm{s }$ | 参考高度风速                         |
| `wind_direction`    | (1,) | $\mathrm{}^{\circ}$        | 参考高度风向                         |
| `wind_shear_factor` | (1,) | —                          | 仅在 `enable_wind_shear=True` 时出现；内部默认值为 `1.0` |

### 输出

| 名称          | 维度 | 单位                       | 说明             |
| ------------- | ---- | -------------------------- | ---------------- |
| `steady_wind` | (3,) | $\mathrm{m} / \mathrm{s }$ | 机体系稳态风向量 |

无状态，无参数。

## Config

| 字段                | 类型            | 默认值           | 说明                              |
| ------------------- | --------------- | ---------------- | --------------------------------- |
| `enable_wind_shear` | bool | False | 是否暴露 `wind_shear_factor` 输入 |

## 数学模型

NED 中构造风矢量：

$$V_{\text{ned}} = -V_{\text{wind}} \cdot [\cos\psi, \sin\psi, 0]^T$$

若启用风切变：

$$V_{\text{ned}} \leftarrow V_{\text{ned}} \cdot f_{\text{shear}}$$

用四元数共轭转换到 BODY：

$$V_{\text{body}} = \operatorname{rotate}(q^*, V_{\text{ned}})$$

## 使用说明

- 负号表示风向按"风来自该方向"的工程语义解释
- `wind_direction` 单位为 **deg**（与 SI 默认不同）
- 输出在 BODY 坐标系，可直接叠加到气动速矢

## 示例

```python
from fly_ruler_std.blocks.wind import SteadyWind

wind = system.add_block(
    SteadyWind,
    name="steady_wind",
    config=SteadyWind.Config(enable_wind_shear=True),
)
system.wire(body.quat >> wind.quat)
```

## 相关页面

- [WindShear](/guide/blocks/wind/wind-shear)
- [DrydenTurbulence](/guide/blocks/wind/dryden-turbulence)
- [RigidBody6DOF](/guide/blocks/physics/rigid-body-6dof)
