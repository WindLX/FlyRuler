# Mux

## Purpose

将多个输入信号按顺序拼接为单个向量输出。

## Description

`Mux` 是直接馈通 Block。其输出 `out` 由 `in0`、`in1`、… 依配置顺序沿轴 `0` 串接得到，适合将多个子系统信号打包后送入下游线性系统或记录链路。

## Ports

输入端口数量由 `input_sizes` 决定，输出为总维度向量。

| 名称 | 类型 | 维度 | 说明 |
| --- | --- | --- | --- |
| `in0`, `in1`, ... | Input | `(size_i,)` | 待拼接输入 |
| `out` | Output | `(sum(input_sizes),)` | 拼接结果 |

## States

无状态。

## Parameters

无参数。

## Configuration

| 字段 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `input_sizes` | `list[int]` | `[1]` | 各输入信号维度 |

## Mathematical Model / Governing Equations

```text
out = concatenate([in0, in1, ..., inN], axis=0)
```

## Units and Frames

- `Mux` 不做单位检查。
- 只有在下游对象明确接受该向量语义时，混合不同物理量才是合理的。

## Behavior Notes

- 直接馈通。
- 输出顺序完全由 `input_sizes` 对应的输入端口顺序决定。

## Typical Use

- 构造控制输入向量
- 将分散状态量组合后送入 `StateSpace`

## Example

```python
mux = system.add_block(Mux, name="cmd_mux", config=Mux.Config(input_sizes=[1, 1, 3]))
```

## See Also

- [Demux](/std/blocks/demux)
- [Selector](/std/blocks/selector)
