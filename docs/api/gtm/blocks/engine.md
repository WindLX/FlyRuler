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

油门指令先限幅，再经过配置选择的滞后模型得到有效油门，最后由静态多项式映射到参考转速与推力。默认一阶模型为 `δ̇ = (δ_c − δ) / τ`，原二阶模型为 `ẋ_e = (A x_e + B δ_c) / c`、`δ = C x_e`。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>GTMConfig</code> | <code>—</code> | GTM 配置，提供滞后、推力/转速多项式及安装几何。 |

> [!NOTE]
>
> 使用 `cfg.engine.lag.trim_state(throttle)` 初始化 `lag_state`。一阶模型含一个有效油门状态，原二阶模型含两个抽象内部状态。

实现位置：`models/fr_gtm/src/fr_gtm/blocks/engine.py:118`
