# Demux

## Purpose

将单一输入向量按配置尺寸拆分为多个输出端口。

## Description

`Demux` 是 `Mux` 的逆向路由对象。输入端口 `in` 的总维度等于 `sum(output_sizes)`，Block 按顺序切片并输出到 `out0`、`out1`、…。

## Ports

| 名称 | 类型 | 维度 | 说明 |
| --- | --- | --- | --- |
| `in` | Input | `(sum(output_sizes),)` | 输入向量 |
| `out0`, `out1`, ... | Output | `(size_i,)` | 切片结果 |

## States

无状态。

## Parameters

无参数。

## Configuration

| 字段 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `output_sizes` | `list[int]` | `[1]` | 各输出切片维度 |

## Mathematical Model / Governing Equations

```text
out0 = in[0:size0]
out1 = in[size0:size0+size1]
...
```

## Units and Frames

拆分前后的单位与语义由模型设计者定义，Block 本身不校验。

## Behavior Notes

- 直接馈通。
- 若 `output_sizes` 与下游期望不一致，错误会在连接或运行时暴露。

## Typical Use

- 从状态向量中拆分子系统输入
- 将复合传感器总线分配给多个控制模块

## Example

```python
demux = system.add_block(Demux, name="sensor_demux", config=Demux.Config(output_sizes=[3, 3, 1]))
```

## See Also

- [Mux](/std/blocks/mux)
- [Selector](/std/blocks/selector)
