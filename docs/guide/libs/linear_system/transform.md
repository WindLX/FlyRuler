# transform

状态空间线性变换：相似变换与平衡实现。

## 函数列表

### `similarity_transform(A, B, C, D, T) -> (A_tilde, B_tilde, C_tilde, D_tilde)`

相似变换 $x = Tz$：

$$\tilde{A} = T^{-1}AT,\quad \tilde{B} = T^{-1}B,\quad \tilde{C} = CT,\quad \tilde{D} = D$$

### `balreal(A, B, C) -> (A_bal, B_bal, C_bal, T, hsv)`

平衡实现（Balanced Realization）。找到变换矩阵 $T$ 使得可控 Gramian 与可观 Gramian 相等且对角：

$$W_c = W_o = \operatorname{diag}(\text{hsv})$$

返回值：

| 返回值  | 说明            |
| ------- | --------------- |
| `A_bal` | 平衡化 $A$ 矩阵 |
| `B_bal` | 平衡化 $B$ 矩阵 |
| `C_bal` | 平衡化 $C$ 矩阵 |
| `T`     | 变换矩阵        |
| `hsv`   | Hankel 奇异值   |

## 示例

```python
from fly_ruler_std.libs.linear_system import similarity_transform, balreal

# 相似变换
A_t, B_t, C_t, D_t = similarity_transform(A, B, C, D, T)

# 平衡实现
A_b, B_b, C_b, T, hsv = balreal(A, B, C)
print(f"Hankel 奇异值: {hsv}")
```

## 相关页面

- [analysis](/guide/libs/linear_system/analysis)
- [design](/guide/libs/linear_system/design)
