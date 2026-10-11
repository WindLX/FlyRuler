# fr_gtm.blocks.engine

> 本页由 `fr-docs gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

GTM 双发推力与力矩 Block。

## 公开成员

| 名称                          | 类型 | 定义位置 |
| ----------------------------- | ---- | -------- |
| [`Engine`](#engine)           | 函数 | 本页     |
| [`EngineLoads`](#engineloads) | 函数 | 本页     |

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

实现位置：`models/fr_gtm/src/fr_gtm/blocks/engine.py:141`

<a id="engineloads"></a>

### `EngineLoads`

```python
def EngineLoads(cfg: GTMConfig) -> None
```

无状态双发载荷，供连续反馈图将滞后状态与载荷求值分开。

输入为实际有效油门（百分点）、机体系角速率（rad/s）、当地压力比及动压（Pa）。它们决定当前推力、安装力矩和转子陀螺力矩；油门命令不直接参与当前载荷。这里复用Engine的同一载荷函数，不新增发动机动态、不复制多项式或在下游重建推力。状态及命令限幅由调用方的滞后块拥有。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>GTMConfig</code> | <code>—</code> | GTM配置，提供发动机载荷映射、安装几何及参考面积。 |

实现位置：`models/fr_gtm/src/fr_gtm/blocks/engine.py:118`
