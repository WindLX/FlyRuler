# fr_gtm.blocks.engine

> 本页由 `fr-docs gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

GTM 双发推力与力矩 Block。

## 公开成员

| 名称                | 类型 | 定义位置 |
| ------------------- | ---- | -------- |
| [`Engine`](#engine) | 函数 | 本页     |

## 定义

<a id="engine"></a>

### `Engine`

```python
def Engine(cfg: GTMConfig) -> None
```

由油门指令、空速与机体角速率计算双发 FRD 载荷。

油门指令先经过原始 NASA 缩比 GTM 的 JetCat P70 二阶滞后得到有效油门，再由静态多项式映射到参考转速与推力。滞后状态为 `ẋ_e = (A x_e + B δ_c) / c`、`δ = C x_e`，其中 `δ_c` 是钳位到 `[command_lower, command_upper]` 的指令百分比，`c` 是 `time_scale`。系数按行优先展开成标量运算，避免依赖后端 matmul 的常量折叠。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>GTMConfig</code> | <code>—</code> | GTM 配置，提供滞后矩阵、拉力/参考 RPM 多项式、安装几何与参考面积。 |

> [!NOTE]
>
> 二阶滞后的两个内部状态由本实现定义，既不是油门位置也不是双转子转速，也不是可测量。`lag_state` 必须按 `EngineLagConfig.trim_state` 初始化到当前指令对应的配平值，否则会在仿真起点人为制造一段推力暂态。

实现位置：`models/fr_gtm/src/fr_gtm/blocks/engine.py:118`
