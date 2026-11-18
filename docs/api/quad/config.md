# fr_quad.config

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

四旋翼整机配置聚合与 TOML 输入；局部物理校验由各组件拥有。

## 公开成员

| 名称                                  | 类型 | 定义位置 |
| ------------------------------------- | ---- | -------- |
| [`QuadRotorConfig`](#quadrotorconfig) | 类   | 本页     |
| [`load_config`](#load_config)         | 函数 | 本页     |

## 定义

<a id="quadrotorconfig"></a>

### `QuadRotorConfig`

```python
class QuadRotorConfig(BaseModel)
```

组合质量、电机、载荷、接触和传感器配置。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>model_config</code> | — | 冻结局部结构并拒绝未知字段的 Pydantic 校验策略。 |
| <code>mass</code> | <code>MassConfig</code> | 标称质量与惯量，以及质量特性扰动上界。 |
| <code>motor</code> | <code>MotorConfig</code> | 指令到 RPM 标定及一阶动态。 |
| <code>aero</code> | <code>RotorLoadsConfig</code> | RPM 到载荷标定、安装几何、机体阻力与载荷扰动上界。 |
| <code>ground</code> | <code>GroundContactConfig</code> | std 四点滑橇配置，默认启用；由 std 校验接触数据。 |
| <code>sensor_noise</code> | <code>SensorNoiseConfig</code> | 19 通道标准差。随机采样由调用方负责。 |

> [!NOTE]
>
> 初始姿态、转速和运行时参数不属于整机编译配置。局部结构值使用不可变 tuple；std ground 配置保留其既有可变契约。修改组件后需重建模型。

<a id="quadrotorconfig-model_config"></a>

#### `model_config`

```python
model_config = ConfigDict(frozen=True, extra='forbid')
```

实现位置：`models/fr_quad/src/fr_quad/config.py:63`

<a id="quadrotorconfig-mass"></a>

#### `mass`

```python
mass: MassConfig = MassConfig()
```

实现位置：`models/fr_quad/src/fr_quad/config.py:64`

<a id="quadrotorconfig-motor"></a>

#### `motor`

```python
motor: MotorConfig = MotorConfig()
```

实现位置：`models/fr_quad/src/fr_quad/config.py:65`

<a id="quadrotorconfig-aero"></a>

#### `aero`

```python
aero: RotorLoadsConfig = RotorLoadsConfig()
```

实现位置：`models/fr_quad/src/fr_quad/config.py:66`

<a id="quadrotorconfig-ground"></a>

#### `ground`

```python
ground: GroundContactConfig = _default_ground_config()
```

实现位置：`models/fr_quad/src/fr_quad/config.py:67`

<a id="quadrotorconfig-sensor_noise"></a>

#### `sensor_noise`

```python
sensor_noise: SensorNoiseConfig = SensorNoiseConfig()
```

实现位置：`models/fr_quad/src/fr_quad/config.py:68`

实现位置：`models/fr_quad/src/fr_quad/config.py:47`

<a id="load_config"></a>

### `load_config`

```python
def load_config(path: str | Path) -> QuadRotorConfig
```

读取 mass/motor/aero/ground/sensor_noise 分组的 TOML 配置。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>path</code> | <code>str \| Path</code> | <code>—</code> | TOML 文件路径，相对调用方当前目录或绝对路径。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>QuadRotorConfig</code> | 完成局部物理校验的整机配置；省略的小节使用标称默认值。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>FileNotFoundError</code> | 配置文件不存在。 |
| <code>ValueError</code> | TOML 语法、字段、标定、惯量或接触配置不合法。 |

```python
from fr_quad import load_config
cfg = load_config("models/fr_quad/config.toml")
```

实现位置：`models/fr_quad/src/fr_quad/config.py:71`
