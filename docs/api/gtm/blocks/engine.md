# fr_gtm.blocks.engine

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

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

由油门、空速与机体角速率计算双发 FRD 载荷。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>GTMConfig</code> | <code>—</code> | GTM 配置，提供发动机拉力/参考 RPM 多项式、安装几何与参考面积。 |

> [!NOTE]
>
> 作动器第 4 通道（零基索引 3）是油门百分比。左右发动机共用同一套参考 RPM/推力多项式，但保留各自的安装方向与位置向量，用于力方向与偏置力矩。

实现位置：`models/fr_gtm/src/fr_gtm/blocks/engine.py:117`
