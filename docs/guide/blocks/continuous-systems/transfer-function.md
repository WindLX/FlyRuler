# TransferFunction

SISO 传递函数 Block。接收分子/分母多项式系数，内部自动转换为可控规范型实现。

## 端口

| 名称 | 类型                        | 维度                        | 说明                         |
| ---- | --------------------------- | --------------------------- | ---------------------------- |
| `u`  | Input            | (1,)                        | 输入信号                     |
| `y`  | Output           | (1,)                        | 输出信号                     |
| `x`  | Continuous State | (n,) | 规范型状态，n = len(den) - 1 |

无参数端口——分子/分母系数在 Config 中固定。

## Config

| 字段  | 类型          | 说明                                    |
| ----- | ------------- | --------------------------------------- |
| `num` | `list[float]` | 分子系数 [b0, b1, ..., bn]              |
| `den` | `list[float]` | 分母系数 [1, a1, ..., an]，首项必须为 1 |

## 数学模型

给定传递函数：

$$H(s) = \frac{b_0 s^n + b_1 s^{n-1} + \cdots + b_n}{s^n + a_1 s^{n-1} + \cdots + a_n}$$

Block 内调用 `controllable_canonical_form(num, den)` 构造 (A, B, C, D)，实际计算为：

$$\dot{x} = A x + B u$$
$$y = C x + D u$$

其中 A 为 n×n 矩阵，B 为 n×1，C 为 1×n，D 为 1×1。

## 使用说明

- 分母首项必须是 1.0；如果原始传递函数分母首项不等于 1，需先归一化
- 内部在 `__init__` 时完成规范型转换，编译后不依赖外部参数
- 仅支持 SISO 系统（单入单出）；多变量系统请使用 `StateSpace`
- 分子阶次 ≤ 分母阶次，不足时前方补 0

## 示例

```python
from fly_ruler_std.blocks.continous import TransferFunction

# H(s) = (2s + 1) / (s^2 + 3s + 2)
tf = system.add_block(
    TransferFunction,
    name="lowpass",
    config=TransferFunction.Config(num=[0, 2, 1], den=[1, 3, 2]),
)
```

## 与 StateSpace 对比

|              | $\mathrm{TransferFunction}$ | $\mathrm{StateSpace}$ |
| ------------ | --------------------------- | --------------------- |
| 输入形式     | 多项式系数                  | 矩阵                  |
| 支持 MIMO    | 否                          | 是                    |
| 运行时改参数 | 否（Coefficient 固定）      | 是（A/B/C/D 为参数）  |

## 相关页面

- [StateSpace](/guide/blocks/continuous-systems/state-space)
- [ZeroPole](/guide/blocks/continuous-systems/zero-pole)
- [linear_system (canonical)](/guide/libs/linear_system/canonical)
