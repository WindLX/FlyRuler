# analysis

线性系统分析：可控性、可观性、稳定性、极零点、频域裕度。

## 可控性与可观性

| 函数                           | 说明                                                |
| ------------------------------ | --------------------------------------------------- |
| `controllability_matrix(A, B)` | 可控性矩阵 $\mathcal{C} = [B, AB, \dots, A^{n-1}B]$ |
| `observability_matrix(A, C)`   | 可观性矩阵 $\mathcal{O} = [C; CA; \dots; CA^{n-1}]$ |
| `is_controllable(A, B)`        | 是否可控（矩阵秩判据）                              |
| `is_observable(A, C)`          | 是否可观（矩阵秩判据）                              |
| `is_stabilizable(A, B)`        | 是否可镇定                                          |
| `is_detectable(A, C)`          | 是否可检测                                          |

## 极点与零点

| 函数                  | 说明                                    |
| --------------------- | --------------------------------------- |
| `poles(A)`            | 系统极点（$A$ 的特征值）                |
| `zeros(A, B, C, D)`   | 传输零点                                |
| `is_stable(A)`        | 是否渐近稳定（所有 $\Re(\lambda) < 0$） |
| `dc_gain(A, B, C, D)` | 稳态增益 $G(0) = -CA^{-1}B + D$         |

## Gramian

| 函数                            | 说明             |
| ------------------------------- | ---------------- |
| `gramian_controllability(A, B)` | 连续可控 Gramian |
| `gramian_observability(A, C)`   | 连续可观 Gramian |

## 频域分析

| 函数                   | 说明                                                    |
| ---------------------- | ------------------------------------------------------- |
| `stability_margins(L)` | 稳定裕度（增益裕度、相位裕度），基于回路传递函数 $L(s)$ |

## 示例

```python
from fly_ruler_std.libs.linear_system import (
    is_stable, poles, dc_gain, is_controllable,
)

if not is_stable(A):
    print(f"不稳定极点: {poles(A)}")

if is_controllable(A, B):
    print("系统可控")

K_dc = dc_gain(A, B, C, D)
```

## 相关页面

- [design](/guide/libs/linear_system/design)
- [StateSpace](/guide/blocks/continuous-systems/state-space)
