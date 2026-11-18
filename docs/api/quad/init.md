# fr_quad.init

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

物理初值、原生后端输入打包与主机观测读取。

## 公开成员

| 名称                                          | 类型 | 定义位置 |
| --------------------------------------------- | ---- | -------- |
| [`build_initial_state`](#build_initial_state) | 函数 | 本页     |
| [`build_input`](#build_input)                 | 函数 | 本页     |
| [`read_observation`](#read_observation)       | 函数 | 本页     |
| [`Observation`](#observation)                 | 类   | 本页     |

## 定义

<a id="build_initial_state"></a>

### `build_initial_state`

```python
def build_initial_state(model: RuntimeInstance[T], cfg: QuadRotorConfig | None = None, *, altitude_agl_m: float = 0.0, motor_rpm: float = 5271.2117152035735, position: BuildValue[NumpyArray] | None = None, velocity_body: BuildValue[NumpyArray] = (0.0, 0.0, 0.0), quaternion: BuildValue[NumpyArray] | None = None, rates_body: BuildValue[NumpyArray] = (0.0, 0.0, 0.0), paths: QuadPaths = _ROOT) -> T
```

从主机物理初值构造后端原生状态，保留未指定的父系统状态默认值。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>RuntimeInstance[T]</code> | <code>—</code> | 已绑定的运行实例；返回值保持其数组类型。 |
| <code>cfg</code> | <code>QuadRotorConfig \| None</code> | <code>None</code> | 与模型一致的配置，省略时使用标称配置。 |
| <code>altitude_agl_m</code> | <code>float</code> | <code>0.0</code> | 静态接触预压姿态上移的距离，m，有限非负。 |
| <code>motor_rpm</code> | <code>float</code> | <code>5271.2117152035735</code> | 四旋翼统一初始转速，rpm，有限非负；默认是原标称近似悬停值。 |
| <code>position</code> | <code>BuildValue[NumpyArray] \| None</code> | <code>None</code> | 可选 NED 重心位置，m；给定后不解地面姿态，且不能叠加离地距离。 |
| <code>velocity_body</code> | <code>BuildValue[NumpyArray]</code> | <code>(0.0, 0.0, 0.0)</code> | 初始 FRD 地速，m/s，不是空气相对速度。 |
| <code>quaternion</code> | <code>BuildValue[NumpyArray] \| None</code> | <code>None</code> | 可选 scalar-first BODY-to-NED 单位四元数，不自动归一化。 |
| <code>rates_body</code> | <code>BuildValue[NumpyArray]</code> | <code>(0.0, 0.0, 0.0)</code> | 初始 FRD 角速度，rad/s。 |
| <code>paths</code> | <code>QuadPaths</code> | <code>_ROOT</code> | 生产实例的路径目录，支持嵌套实例。 |

**返回**

| 类型           | 说明                                                       |
| -------------- | ---------------------------------------------------------- |
| <code>T</code> | 后端原生 x；转速是初态而非命令，不自动保证悬停或电机平衡。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>ValueError</code> | 初值非有限、形状错误、转速/距离为负或四元数不是单位四元数。 |

> [!NOTE]
>
> 默认位置与姿态复用 std 静态地面求解；转速为零、运行时参数为标称值才对应地面平衡。关闭接触时默认重心位置是 (0,0,-altitude_agl_m)。此函数是主机初始化入口，不用于 JAX tracing；原生数组可直接用 model.x.build。

实现位置：`models/fr_quad/src/fr_quad/init.py:27`

<a id="build_input"></a>

### `build_input`

```python
def build_input(model: RuntimeInstance[T], command: BuildValue[T], *, wind_ned: BuildValue[T] | None = None, sensor_noise: BuildValue[T] | None = None, paths: QuadPaths = _ROOT) -> T
```

按路径打包命令、NED 风和标准化噪声，保持后端类型及可微语义。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>RuntimeInstance[T]</code> | <code>—</code> | 已绑定的运行实例。 |
| <code>command</code> | <code>BuildValue[T]</code> | <code>—</code> | FR/RL/FL/RR 四路归一化指令，名义范围 [-1,1]。 |
| <code>wind_ned</code> | <code>BuildValue[T] \| None</code> | <code>None</code> | 三路 NED 风速，m/s，省略时零风。 |
| <code>sensor_noise</code> | <code>BuildValue[T] \| None</code> | <code>None</code> | 19 路标准化噪声，省略时为零。 |
| <code>paths</code> | <code>QuadPaths</code> | <code>_ROOT</code> | 输入所在的实例或父系统公开路径。 |

**返回**

| 类型           | 说明                                             |
| -------------- | ------------------------------------------------ |
| <code>T</code> | 后端原生 u，未指定的其他实例输入保留声明默认值。 |

**异常**

| 类型                    | 说明                      |
| ----------------------- | ------------------------- |
| <code>KeyError</code>   | 路径不属于模型。          |
| <code>ValueError</code> | 输入形状不符合 SDK 声明。 |

> [!NOTE]
>
> 不采样、不裁剪、不转 NumPy；可用于 JAX jit/vmap 和 CasADi SX/MX。调用方保证数值有限，物理命令映射与饱和由电机组件执行。

实现位置：`models/fr_quad/src/fr_quad/init.py:100`

<a id="read_observation"></a>

### `read_observation`

```python
def read_observation(model: RuntimeInstance[T], y: T, *, clean: bool = False, paths: QuadPaths = _ROOT) -> Observation
```

在显式主机边界读取物理反馈，不从模型状态推测测量值。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>RuntimeInstance[T]</code> | <code>—</code> | 与输出对应的运行实例。 |
| <code>y</code> | <code>T</code> | <code>—</code> | 完整输出向量。 |
| <code>clean</code> | <code>bool</code> | <code>False</code> | 为真时读取无噪声 clean_y，默认读取测量 y。 |
| <code>paths</code> | <code>QuadPaths</code> | <code>_ROOT</code> | 公开输出路径目录。 |

**返回**

| 类型                     | 说明                                     |
| ------------------------ | ---------------------------------------- |
| <code>Observation</code> | 不可变主机观测，保持物理通道单位与顺序。 |

实现位置：`models/fr_quad/src/fr_quad/init.py:158`

<a id="observation"></a>

### `Observation`

```python
class Observation(position_ned: tuple[float, float, float], velocity_ned: tuple[float, float, float], euler: tuple[float, float, float], rates_body: tuple[float, float, float], specific_force_body: tuple[float, float, float], motor_rpms: tuple[float, float, float, float])
```

主机物理观测；位置/速度为 NED，角度与角速率为 rad/rad/s。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>position_ned</code> | <code>tuple[float, float, float]</code> | 三维位置，m。 |
| <code>velocity_ned</code> | <code>tuple[float, float, float]</code> | 三维速度，m/s。 |
| <code>euler</code> | <code>tuple[float, float, float]</code> | roll/pitch/yaw，rad。 |
| <code>rates_body</code> | <code>tuple[float, float, float]</code> | FRD p/q/r，rad/s。 |
| <code>specific_force_body</code> | <code>tuple[float, float, float]</code> | 排除重力、包含接触载荷的 FRD 比力，m/s^2。 |
| <code>motor_rpms</code> | <code>tuple[float, float, float, float]</code> | FR/RL/FL/RR 四路 RPM。 |

<a id="observation-position_ned"></a>

#### `position_ned`

```python
position_ned: tuple[float, float, float]
```

实现位置：`models/fr_quad/src/fr_quad/init.py:150`

<a id="observation-velocity_ned"></a>

#### `velocity_ned`

```python
velocity_ned: tuple[float, float, float]
```

实现位置：`models/fr_quad/src/fr_quad/init.py:151`

<a id="observation-euler"></a>

#### `euler`

```python
euler: tuple[float, float, float]
```

实现位置：`models/fr_quad/src/fr_quad/init.py:152`

<a id="observation-rates_body"></a>

#### `rates_body`

```python
rates_body: tuple[float, float, float]
```

实现位置：`models/fr_quad/src/fr_quad/init.py:153`

<a id="observation-specific_force_body"></a>

#### `specific_force_body`

```python
specific_force_body: tuple[float, float, float]
```

实现位置：`models/fr_quad/src/fr_quad/init.py:154`

<a id="observation-motor_rpms"></a>

#### `motor_rpms`

```python
motor_rpms: tuple[float, float, float, float]
```

实现位置：`models/fr_quad/src/fr_quad/init.py:155`

<a id="observation-__init__"></a>

#### `__init__`

```python
def __init__(position_ned: tuple[float, float, float], velocity_ned: tuple[float, float, float], euler: tuple[float, float, float], rates_body: tuple[float, float, float], specific_force_body: tuple[float, float, float], motor_rpms: tuple[float, float, float, float]) -> None
```

实现位置：`models/fr_quad/src/fr_quad/init.py`

实现位置：`models/fr_quad/src/fr_quad/init.py:137`
