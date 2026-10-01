# fr_quad.blocks.sensor

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

外部驱动噪声的确定性 19 通道观测向量。

## 公开成员

| 名称                        | 类型 | 定义位置 |
| --------------------------- | ---- | -------- |
| [`SENSOR_DIM`](#sensor_dim) | 属性 | 本页     |
| [`QuadSensor`](#quadsensor) | 函数 | 本页     |

## 定义

<a id="sensor_dim"></a>

### `SENSOR_DIM`

```python
SENSOR_DIM = 19
```

观测向量的通道数：位置、速度、欧拉角、角速度、比力各 3 路，加 4 路转速。

实现位置：`models/fr_quad/src/fr_quad/blocks/sensor.py:7`

<a id="quadsensor"></a>

### `QuadSensor`

```python
def QuadSensor(cfg: SensorNoiseConfig) -> None
```

返回干净真值与叠加按标准差缩放的标准化噪声后的测量值。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>SensorNoiseConfig</code> | <code>—</code> | 传感器噪声配置，提供 19 个通道各自的 1σ 标准差。 |

> [!NOTE]
>
> 输入端口：`position` 为 `(3,)` m，`velocity` 为 `(3,)` m/s，`euler` 为 `(3,)` rad，`gyro` 为 `(3,)` rad/s，`specific_force` 为 `(3,)` m/s^2， `rpm` 为 `(4,)` rpm（固定旋翼顺序），`noise` 为 `(19,)` 标准化样本。
>
> 若希望按高斯解释，`noise` 应传入零均值、单位方差样本，全部取零则观测完全确定。采样率、相关性、零偏与随机种子都由调用方负责，该块不保存隐藏状态。
>
> 输出端口 `clean_y` 与 `measurement` 均为 `(19,)`，通道顺序为 NED 位置 `0:3`（m）、NED 速度 `3:6`（m/s）、FRD 欧拉角 `6:9`（rad）、FRD 机体角速度 `9:12`（rad/s）、FRD 比力 `12:15`（m/s^2）和四个旋翼转速 `15:19`（rpm，固定旋翼顺序）。

实现位置：`models/fr_quad/src/fr_quad/blocks/sensor.py:11`
