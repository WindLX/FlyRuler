# StateSpace

标准线性连续时间状态空间模型：$\dot{x} = A x + B u$，$y = C x + D u$。

## 端口

| 名称 | 类型             | 维度    | 说明     |
| ---- | ---------------- | ------- | -------- |
| `u`  | Input            | (udim,) | 控制输入 |
| `y`  | Output           | (ydim,) | 系统输出 |
| `x`  | Continuous State | (xdim,) | 状态向量 |

## 参数

| 名称 | 维度         | 默认值                          | 说明         |
| ---- | ------------ | ------------------------------- | ------------ |
| `A`  | (xdim, xdim) | 零矩阵                          | 状态矩阵     |
| `B`  | (xdim, udim) | 零矩阵                          | 输入矩阵     |
| `C`  | (ydim, xdim) | 矩形单位阵（`min(ydim, xdim)`） | 输出矩阵     |
| `D`  | (ydim, udim) | 零矩阵                          | 直接传递矩阵 |

## Config

| 字段   | 类型 | 默认值 | 说明     |
| ------ | ---- | ------ | -------- |
| `xdim` | int  | 1      | 状态维度 |
| `udim` | int  | 1      | 输入维度 |
| `ydim` | int  | 1      | 输出维度 |

## 数学模型

$$\dot{x} = A x + B u$$
$$y = C x + D u$$

A, B, C, D 矩阵作为**参数**，每步可通过 `model.build_p` 更新，因此支持参数时变系统。

## 使用说明

- 矩阵维度由 Config 定义，实际值在 `build_p` 时传入
- 输出包含 `D @ u` 项，因此存在直接传递
- 对物理单位保持中立，解析由外部模型定义
- 是最通用的线性动态 Block——`TransferFunction` 和 `ZeroPole` 都是其特例
- 默认值策略：A/B/D 为零矩阵，C 为矩形单位阵，使默认系统处于静止中性状态，便于结构检查

## 示例

```python
import numpy as np
from fly_ruler_std.blocks.continous import StateSpace

ss = system.add_block(
    StateSpace,
    name="plant",
    config=StateSpace.Config(xdim=2, udim=1, ydim=1),
)

p = model.build_p({
    ss.A.path: np.array([[0.0, 1.0], [-2.0, -3.0]]),
    ss.B.path: np.array([[0.0], [1.0]]),
    ss.C.path: np.array([[1.0, 0.0]]),
    ss.D.path: np.array([[0.0]]),
})
```

## 相关页面

- [TransferFunction](/guide/blocks/continuous-systems/transfer-function)
- [ZeroPole](/guide/blocks/continuous-systems/zero-pole)
- [linear_system](/guide/libs/linear_system/)
