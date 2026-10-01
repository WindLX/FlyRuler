# fr_gtm.blocks.wind

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

由标准风 Block 组合而成的 GTM 风子系统。

## 公开成员

| 名称                        | 类型 | 定义位置 |
| --------------------------- | ---- | -------- |
| [`WindParams`](#windparams) | 函数 | 本页     |
| [`Wind`](#wind)             | 函数 | 本页     |

## 定义

<a id="windparams"></a>

### `WindParams`

```python
def WindParams() -> None
```

稳态风与湍流 Block 共享的运行时风参数。

> [!NOTE]
>
> 风向为从 NED 北向顺时针的弧度。`SteadyWind` 与 `DrydenTurbulence` 现在消费同一套 SI 角度单位，因此无需模型侧换算或兼容分支。

实现位置：`models/fr_gtm/src/fr_gtm/blocks/wind.py:16`

<a id="wind"></a>

### `Wind`

```python
def Wind(cfg: GTMConfig) -> None
```

组合经风切变修正的稳态风与带门控的 Dryden 湍流。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>GTMConfig</code> | <code>—</code> | GTM 配置，提供跑道高度、低空风强度、高空尺度长度与翼展。 |

> [!NOTE]
>
> Dryden 滤波器时间常数由机体系速度模值驱动，刻意不使用经风修正的真空速，否则会经气动模型形成 Block 级代数环。湍流参数为零时同时门控激励与输出，但保留标准 Dryden 状态布局不变。

实现位置：`models/fr_gtm/src/fr_gtm/blocks/wind.py:33`
