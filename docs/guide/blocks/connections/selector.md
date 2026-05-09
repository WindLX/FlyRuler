# Selector

从输入向量中按索引选取子集构成输出。

## 端口

| 名称  | 类型   | 维度           | 说明     |
| ----- | ------ | -------------- | -------- |
| `in`  | Input  | (input_size,)  | 输入向量 |
| `out` | Output | (output_size,) | 选取结果 |

无状态，无参数。

## Config

| 字段             | 类型      | 默认值 | 说明                                 |
| ---------------- | --------- | ------ | ------------------------------------ |
| `input_size`     | int       | 1      | 输入维度                             |
| `output_size`    | int       | 1      | 输出维度（应 = len(select_indices)） |
| `select_indices` | list[int] | [0]    | 要抽取的索引                         |

## 数学模型

$$\text{out} = \text{in}[\text{select\_indices}]$$

## 使用说明

- 直接馈通
- 可通过重复索引实现信号复制（如 `[1, 1, 3]`）
- `output_size` 应与 `len(select_indices)` 一致，源码未强制校验

## 示例

```python
from fly_ruler_std.blocks.connection import Selector

# 从 6 维向量中提取 1 号和 4 号分量
sel = system.add_block(
    Selector,
    name="pitch",
    config=Selector.Config(input_size=6, output_size=2, select_indices=[1, 4]),
)
```

## 相关页面

- [Mux](/guide/blocks/connections/mux)
- [Demux](/guide/blocks/connections/demux)
