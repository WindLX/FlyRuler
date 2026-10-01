# fr_gtm.blocks.sensor

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

由外部噪声驱动的 GTM 因果物理反馈。

## 公开成员

| 名称                | 类型 | 定义位置 |
| ------------------- | ---- | -------- |
| [`Sensor`](#sensor) | 函数 | 本页     |

## 定义

<a id="sensor"></a>

### `Sensor`

```python
def Sensor(cfg: SensorConfig = _DEFAULT_CONFIG) -> None
```

组装 17 个物理反馈通道并施加传感器误差。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>SensorConfig</code> | <code>_DEFAULT_CONFIG</code> | 各传感器通道的偏置、比例与白噪声标准差，顺序与反馈向量一致。 |

> [!NOTE]
>
> 历史 GTM 观测会在末尾追加四个作动器指令遥测值，这些值由 `fr_gtm.system` 在本 Block 之外拼接。把指令输入排除在物理传感器之外，才使 `feedback_y` 成为适合内部闭环控制的因果信号。气动角、欧拉姿态与机体角速率按冻结的 gtm_ad 布局以度输出，而动力学内部使用弧度。

实现位置：`models/fr_gtm/src/fr_gtm/blocks/sensor.py:11`
