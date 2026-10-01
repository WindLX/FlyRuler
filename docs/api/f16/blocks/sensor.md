# fr_f16.blocks.sensor

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

确定性的 23 通道 F-16 观测模型。

## 公开成员

| 名称                        | 类型 | 定义位置 |
| --------------------------- | ---- | -------- |
| [`SENSOR_DIM`](#sensor_dim) | 属性 | 本页     |
| [`F16Sensor`](#f16sensor)   | 函数 | 本页     |

## 定义

<a id="sensor_dim"></a>

### `SENSOR_DIM`

```python
SENSOR_DIM = 23
```

观测向量的通道数：位置、速度、欧拉角、角速度、比力各 3 路，加 5 个标量。

实现位置：`models/fr_f16/src/fr_f16/blocks/sensor.py:7`

<a id="f16sensor"></a>

### `F16Sensor`

```python
def F16Sensor(cfg: F16SensorNoiseConfig) -> None
```

组装真值并叠加外部提供的标准化噪声。

通道顺序为位置、NED 速度、欧拉角、陀螺、比力、迎角、侧滑角、TAS、动压和实际控制量。采样、随机种子、零偏与相关性由调用方负责，不隐藏为模型状态。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>F16SensorNoiseConfig</code> | <code>—</code> | 23 通道一倍标准差尺度配置。 |

实现位置：`models/fr_f16/src/fr_f16/blocks/sensor.py:11`
