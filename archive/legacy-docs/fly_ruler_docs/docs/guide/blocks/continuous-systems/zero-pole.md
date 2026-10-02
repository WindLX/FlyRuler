# ZeroPole

零极点形式 Block。接收零极点位置和增益，内部转换为可控规范型实现。

$$H(s) = k \frac{\prod(s - z_i)}{\prod(s - p_i)}$$

## 端口

| 名称 | 类型             | 维度 | 说明                       |
| ---- | ---------------- | ---- | -------------------------- |
| `u`  | Input            | (1,) | 输入信号                   |
| `y`  | Output           | (1,) | 输出信号                   |
| `x`  | Continuous State | (n,) | 规范型状态，n = len(poles) |

无参数端口——零极点和增益在 Config 中固定。

## Config

| 字段    | 类型            | 默认值 | 说明     |
| ------- | --------------- | ------ | -------- |
| `zeros` | `list[complex]` | `[]`   | 零点位置 |
| `poles` | `list[complex]` | `[]`   | 极点位置 |
| `gain`  | `float`         | `1.0`  | 增益系数 |

## 数学模型

Block 初始化时执行以下转换：

1. `num = gain * poly(zeros)` — 零点展开为多项式系数
2. `den = poly(poles)` — 极点展开为多项式系数
3. 调用 `controllable_canonical_form(num, den)` 得到 (A, B, C, D)

运行时等价于 `StateSpace`，但参数由零极点派生。

## 使用说明

- 复极点/复零点必须共轭成对出现，否则多项式系数含虚部会导致异常
- 零点和极点均接受 `complex` 类型，内部仅取实部（调用 `np.real`）
- 如果极点数 > 零点数，num 的补齐由 `poly` 自动处理
- 仅支持 SISO

## 示例

```python
from fly_ruler_std.blocks.continous import ZeroPole, ZeroPoleConfig

# 带一对共轭极点 + 一个实极点的系统
zp = ZeroPole(
    ZeroPoleConfig(
        zeros=[-1.0],
        poles=[-2 + 1j, -2 - 1j, -0.5],
        gain=2.0,
    ),
    name="filter",
)
```

## 与 TransferFunction 对比

|          | $\mathrm{ZeroPole}$  | $\mathrm{TransferFunction}$ |
| -------- | -------------------- | --------------------------- |
| 输入形式 | 零极点 + 增益        | 分子/分母多项式             |
| 适合场景 | 根轨迹设计、模态分析 | 直接给出传递函数            |
| 内部机制 | 先展开后转规范型     | 直接转规范型                |

## 相关页面

- [TransferFunction](/guide/blocks/continuous-systems/transfer-function)
- [StateSpace](/guide/blocks/continuous-systems/state-space)
- [linear_system (canonical)](/guide/libs/linear_system/canonical)
