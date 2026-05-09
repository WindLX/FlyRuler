# WGS84Gravity

基于 WGS84 椭球的纬度/高度修正重力模型，比 `ConstantGravity` 精度更高，适合全球航迹和高空飞行。

## 端口

| 名称    | 类型              | 维度 | 单位                                                   | 说明               |
| ------- | ----------------- | ---- | ------------------------------------------------------ | ------------------ |
| `lla`   | Input  | (3,) | $\mathrm{}^{\circ}$, $\mathrm{}^{\circ}$, $\mathrm{m}$ | [纬度, 经度, 高度] |
| `g_ned` | Output | (3,) | $\mathrm{m} / \mathrm{s}^2$                            | NED 系重力向量     |

无状态，无参数。

## 数学模型

表面重力（Somigliana 公式）：

$$g_0(\phi) = g_e \cdot \frac{1 + k \sin^2\phi}{\sqrt{1 - e^2 \sin^2\phi}}$$

高度修正（平方反比）：

$$g(h) = g_0 \cdot \left(\frac{R_e}{R_e + h}\right)^2$$

输出：$g_{\text{ned}} = [0, 0, g(h)]$

## 使用说明

- 直接馈通
- 纬度、经度输入为度（deg），高度为米（m）
- 经度输入不参与重力计算，保留在 `lla` 接口中仅为导航格式一致

## 示例

```python
from fly_ruler_std.blocks.physics import WGS84Gravity

g = system.add_block(WGS84Gravity, name="wgs84_g")

# 连接到 RigidBody6DOF 的位置输出
system.connect(body.pos_lla, g.lla)
```

## 相关页面

- [ConstantGravity](/guide/blocks/physics/constant-gravity)
- [RigidBody6DOF](/guide/blocks/physics/rigid-body-6dof)
- [coordinates](/guide/libs/coordinates)
