# WGS84Gravity

基于 WGS84 椭球的纬度/高度修正重力模型，比 `ConstantGravity` 精度更高，适合全球航迹和高空飞行。

## 端口

| 名称    | 类型   | 维度 | 单位                                                   | 说明               |
| ------- | ------ | ---- | ------------------------------------------------------ | ------------------ |
| `lla`   | Input  | (3,) | $\mathrm{}^{\circ}$, $\mathrm{}^{\circ}$, $\mathrm{m}$ | [纬度, 经度, 高度] |
| `g_ned` | Output | (3,) | $\mathrm{N}$                                           | NED 系重力向量（力）|
| `mass`  | Input  | (1,) | $\mathrm{kg}$                                          | 仅在 `enable_external_mass=True` 时出现 |

无状态。

## Config

| 字段                   | 类型        | 默认值  | 说明                                 |
| ---------------------- | ----------- | ------- | ------------------------------------ |
| `enable_external_mass` | bool        | False   | 为 True 时质量通过输入端口传入       |
| `mass`                 | list[float] | `[1.0]` | 质量默认值 (kg)，仅在 `enable_external_mass=False` 时生效 |

## 参数

| 名称   | 维度 | 单位          | 默认值         | 说明                                         |
| ------ | ---- | ------------- | -------------- | -------------------------------------------- |
| `mass` | (1,) | $\mathrm{kg}$ | `config.mass`  | 质量，仅在 `enable_external_mass=False` 时声明 |

## 数学模型

表面重力加速度（Somigliana 公式）：

$$g_0(\phi) = g_e \cdot \frac{1 + k \sin^2\phi}{\sqrt{1 - e^2 \sin^2\phi}}$$

高度修正（平方反比）：

$$g(h) = g_0 \cdot \left(\frac{R_e}{R_e + h}\right)^2$$

输出重力（力）：

$$g_{\text{ned}} = [0, 0, m \cdot g(h)]$$

## 使用说明

- 直接馈通
- 纬度、经度输入为度（deg），高度为米（m）
- 经度输入不参与重力计算，保留在 `lla` 接口中仅为导航格式一致
- `enable_external_mass=True` 时质量由外部 Block 实时提供，适合燃油消耗等变质量场景

## 示例

```python
from fly_ruler_std.blocks.physics import WGS84Gravity

# 默认：质量由参数提供（1.0 kg）
g = system.add_block(WGS84Gravity, name="wgs84_g")

# 连接到 RigidBody6DOF 的位置输出
system.wire(body.pos_lla_out >> g.lla)

# 外部传入质量
g = system.add_block(
    WGS84Gravity,
    name="wgs84_g",
    config=WGS84Gravity.Config(enable_external_mass=True),
)
```

## 相关页面

- [ConstantGravity](/guide/blocks/physics/constant-gravity)
- [RigidBody6DOF](/guide/blocks/physics/rigid-body-6dof)
- [coordinates](/guide/libs/coordinates)
