# Demux

将单一输入向量按配置尺寸拆分为多个输出端口。是 `Mux` 的逆操作。

## 端口

| 名称                | 类型   | 维度                 | 说明     |
| ------------------- | ------ | -------------------- | -------- |
| `in`                | Input  | (sum(output_sizes),) | 输入向量 |
| `out0`, `out1`, ... | Output | (size_i,)            | 切片结果 |

无状态，无参数。

## Config

| 字段           | 类型      | 默认值 | 说明           |
| -------------- | --------- | ------ | -------------- |
| `output_sizes` | list[int] | [1]    | 各输出切片维度 |

## 数学模型

$$\text{out}_0 = \text{in}[0:\text{size}_0]$$
$$\text{out}_1 = \text{in}[\text{size}_0:\text{size}_0+\text{size}_1]$$
$$\vdots$$

## 使用说明

- 直接馈通
- `output_sizes` 总和必须等于输入维度，否则连接阶段报错
- 适合从大向量中拆分子系统所需的部分

## 示例

```python
from fly_ruler_std.blocks.connection import Demux

demux = system.add_block(Demux, name="split", config=Demux.Config(output_sizes=[3, 3, 1]))
```

## 相关页面

- [Mux](/guide/blocks/connections/mux)
- [Selector](/guide/blocks/connections/selector)
