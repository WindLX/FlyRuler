# Connections

连接类 Block 用于信号路由：拼接、拆分和选择。

## Block 列表

| $\mathrm{Block}$                   | 功能                    | 典型场景                    |
| ---------------------------------- | ----------------------- | --------------------------- |
| [Mux](/guide/blocks/connections/mux)           | N 路输入 → 1 路输出拼接 | 将分散的力/力矩合并为单向量 |
| [Demux](/guide/blocks/connections/demux)       | 1 路输入 → N 路输出拆分 | 将向量拆分为独立控制通道    |
| [Selector](/guide/blocks/connections/selector) | 从向量中选取指定索引    | 提取某个状态分量或控制通道  |

## 组合示例

```python
# Mux: 将三个标量合并为一个 3 维向量
mux = system.add_block(Mux, name="mux", config=Mux.Config(input_sizes=[1, 1, 1]))
# in0, in1, in2 → out (3,)

# Demux: 将 6 维向量拆回 1+2+3
demux = system.add_block(Demux, name="demux", config=Demux.Config(output_sizes=[1, 2, 3]))
```

## 相关页面

- [System Building](/guide/system-building)
