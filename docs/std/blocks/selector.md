# Selector

## Purpose

从输入向量中按索引提取子集，生成新的输出向量。

## Description

`Selector` 是直接馈通 Block，适用于在不新增状态的情况下对信号进行选通、重排或降维。其输出顺序由 `select_indices` 明确控制。

## Ports

| 名称 | 类型 | 维度 | 说明 |
| --- | --- | --- | --- |
| `in` | Input | `(input_size,)` | 输入向量 |
| `out` | Output | `(output_size,)` | 选取后的输出向量 |

## States

无状态。

## Parameters

无参数。

## Configuration

| 字段 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `input_size` | `int` | `1` | 输入维度 |
| `output_size` | `int` | `1` | 输出维度 |
| `select_indices` | `list[int]` | `[0]` | 要抽取的索引序列 |

## Mathematical Model / Governing Equations

```text
out = in[select_indices]
```

## Units and Frames

`Selector` 不改变单位与坐标系，只改变信号组织方式。

## Behavior Notes

- 直接馈通。
- `output_size` 应与 `len(select_indices)` 语义一致；源码未主动校验，建模时应自行保持一致。
- 可以通过重复索引实现信号复制。

## Typical Use

- 从大状态向量中挑选观测量
- 只提取某些舵面命令、某些加速度通道或姿态分量

## Example

```python
sel = system.add_block(
    Selector,
    name="pitch_channels",
    config=Selector.Config(input_size=6, output_size=2, select_indices=[1, 4]),
)
```

## See Also

- [Mux](/std/blocks/mux)
- [Demux](/std/blocks/demux)
