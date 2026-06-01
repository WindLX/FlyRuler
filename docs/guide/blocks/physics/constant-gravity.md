# ConstantGravity

常值重力输出：$g_{\text{ned}} = [0, 0, m \cdot g_0]$，适合局部、短时、低空仿真。

## 端口

| 名称    | 类型   | 维度 | 单位        | 说明                 |
| ------- | ------ | ---- | ----------- | -------------------- |
| `g_ned` | Output | (3,) | $\mathrm{N}$ | NED 系重力向量（力） |
| `mass`  | Input  | (1,) | $\mathrm{kg}$ | 仅在 `enable_external_mass=True` 时出现 |

无状态。

## Config

| 字段                   | 类型  | 默认值   | 说明                                 |
| ---------------------- | ----- | -------- | ------------------------------------ |
| `g0`                   | float | 9.80665  | 重力加速度常数 (m/s²)                |
| `enable_external_mass` | bool  | False    | 为 True 时质量通过输入端口传入       |
| `mass`                 | list[float] | `[1.0]` | 质量默认值 (kg)，仅在 `enable_external_mass=False` 时生效 |

## 参数

| 名称 | 维度 | 单位                        | 默认值         | 说明              |
| ---- | ---- | --------------------------- | -------------- | ----------------- |
| `g0` | (1,) | $\mathrm{m} / \mathrm{s}^2$ | `config.g0`    | 重力加速度常数    |
| `mass` | (1,) | $\mathrm{kg}$               | `config.mass`  | 质量，仅在 `enable_external_mass=False` 时声明 |

## 数学模型

$$g_{\text{ned}} = \begin{bmatrix} 0 \\ 0 \\ m \cdot g_0 \end{bmatrix}$$

NED 系中 Down 为正，所以重力第三分量为正。

## 使用说明

- 直接馈通（无状态），输出仅依赖参数/输入
- `enable_external_mass=True` 时质量由外部 Block 实时提供，适合燃油消耗等变质量场景
- 适合战术飞行控制律开发和局部动力学验证
- 需要全球范围任务时使用 [WGS84Gravity](/guide/blocks/physics/wgs84-gravity)

## 示例

```python
from fly_ruler_std.blocks.physics import ConstantGravity

# 默认：质量由参数提供（1.0 kg）
g = system.add_block(ConstantGravity, name="gravity")

# 外部传入质量
g = system.add_block(
    ConstantGravity,
    name="gravity",
    config=ConstantGravity.Config(enable_external_mass=True),
)
```

## 相关页面

- [WGS84Gravity](/guide/blocks/physics/wgs84-gravity)
- [RigidBody6DOF](/guide/blocks/physics/rigid-body-6dof)
