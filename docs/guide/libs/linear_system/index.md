# linear_system

线性系统分析、综合与变换工具库，对标 MATLAB Control System Toolbox 的核心功能。

## 模块结构

```
fly_ruler_std.libs.linear_system
├── canonical     # 规范型转换
├── analysis      # 系统分析
├── design        # 控制器设计
└── transform     # 状态空间变换
```

## 子文档

| 子模块                                           | 内容                                                           |
| ------------------------------------------------ | -------------------------------------------------------------- |
| [canonical](/guide/libs/linear_system/canonical) | 规范型转换：`controllable_canonical_form`, `tf2ss`, `ss2tf` 等 |
| [analysis](/guide/libs/linear_system/analysis)   | 系统分析：可控/可观性, 极点/零点, 稳定裕度                     |
| [design](/guide/libs/linear_system/design)       | 控制器设计：LQR, 极点配置, Riccati/Lyapunov 方程, c2d/d2c      |
| [transform](/guide/libs/linear_system/transform) | 状态变换：相似变换, 平衡实现                                   |

## 快速示例

```python
from fly_ruler_std.libs.linear_system import (
    lqr, poles, is_stable, c2d,
    controllable_canonical_form,
)

# LQR 设计
K, P = lqr(A, B, Q, R)

# 检查稳定性
if not is_stable(A - B @ K):
    print("闭环不稳定！")

# 连续 → 离散
Ad, Bd = c2d(A, B, dt=0.01)

# 传递函数 → 状态空间
A, B, C, D = controllable_canonical_form(num=[2, 1], den=[1, 3, 2])
```

## 相关页面

- [StateSpace](/guide/blocks/continuous-systems/state-space)
- [TransferFunction](/guide/blocks/continuous-systems/transfer-function)
- [ZeroPole](/guide/blocks/continuous-systems/zero-pole)
