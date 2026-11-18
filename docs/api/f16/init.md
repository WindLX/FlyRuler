# fr_f16.init

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

F-16 主机初态、后端原生输入与显式主机观测。

## 公开成员

| 名称 | 类型 | 定义位置 |
| --- | --- | --- |
| [`F16InitialCondition`](#f16initialcondition) | 类 | 本页 |
| [`build_initial_state`](#build_initial_state) | 函数 | 本页 |
| [`build_ground_initial_state`](#build_ground_initial_state) | 函数 | 本页 |
| [`build_input`](#build_input) | 函数 | 本页 |
| [`Observation`](#observation) | 类 | 本页 |
| [`read_observation`](#read_observation) | 函数 | 本页 |

## 定义

<a id="f16initialcondition"></a>

### `F16InitialCondition`

```python
class F16InitialCondition(BaseModel)
```

由通用 pyf16 算例换算得到的默认 SI 初始条件。

`pos_ned` 使用 NED，`vel_body` 使用 FRD。欧拉角只是便于人工编辑的初始化形式；编译后的状态存的是 `quat` 属性给出的标量在前 body-to-NED 四元数。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>pos_ned</code> | <code>tuple[float, float, float]</code> | NED 位置 <code>[m]</code>。 |
| <code>vel_body</code> | <code>tuple[float, float, float]</code> | FRD 机体系速度 <code>[m/s]</code>。 |
| <code>euler</code> | <code>tuple[float, float, float]</code> | 欧拉角 <code>[rad]</code>，顺序 <code>[roll, pitch, yaw]</code>。 |
| <code>omega_body</code> | <code>tuple[float, float, float]</code> | FRD 机体角速度 <code>[rad/s]</code>。 |
| <code>control</code> | <code>tuple[float, float, float, float]</code> | 初始控制 <code>[thrust_N, elevator_rad, aileron_rad, rudder_rad]</code>。 |
| <code>quat</code> | <code>list[float]</code> | 由 <code>euler</code> 换算的标量在前 body-to-NED 四元数 <code>[w, x, y, z]</code>。 |

<a id="f16initialcondition-model_config"></a>

#### `model_config`

```python
model_config = ConfigDict(frozen=True, extra='forbid', allow_inf_nan=False)
```

主机初值需有限、定长；状态不属于编译配置。

实现位置：`models/fr_f16/src/fr_f16/init.py:42`

<a id="f16initialcondition-pos_ned"></a>

#### `pos_ned`

```python
pos_ned: tuple[float, float, float] = (0.0, 0.0, -Length.ft_to_m(10000.0))
```

实现位置：`models/fr_f16/src/fr_f16/init.py:44`

<a id="f16initialcondition-vel_body"></a>

#### `vel_body`

```python
vel_body: tuple[float, float, float] = (Speed.fps_to_mps(500.0), 0.0, 0.0)
```

实现位置：`models/fr_f16/src/fr_f16/init.py:45`

<a id="f16initialcondition-euler"></a>

#### `euler`

```python
euler: tuple[float, float, float] = (0.0, 0.0, 0.0)
```

实现位置：`models/fr_f16/src/fr_f16/init.py:46`

<a id="f16initialcondition-omega_body"></a>

#### `omega_body`

```python
omega_body: tuple[float, float, float] = (0.0, 0.0, 0.0)
```

实现位置：`models/fr_f16/src/fr_f16/init.py:47`

<a id="f16initialcondition-control"></a>

#### `control`

```python
control: tuple[float, float, float, float] = (Force.lbf_to_n(1000.0), 0.0, 0.0, 0.0)
```

实现位置：`models/fr_f16/src/fr_f16/init.py:48`

<a id="f16initialcondition-quat"></a>

#### `quat`

```python
quat: list[float]
```

返回标量在前的 body-to-NED 四元数 `[w, x, y, z]`。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>list[float]</code> | 由 <code>euler</code> 换算得到的四元数列表，标量分量在首位。 |

实现位置：`models/fr_f16/src/fr_f16/init.py:51`

实现位置：`models/fr_f16/src/fr_f16/init.py:26`

<a id="build_initial_state"></a>

### `build_initial_state`

```python
def build_initial_state(model: RuntimeInstance[T], cfg: F16Config | None = None, *, initial: F16InitialCondition = _INITIAL, paths: F16Paths = _ROOT) -> T
```

按物理初值初始化刚体、作动器、LEF 与 Dryden。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>RuntimeInstance[T]</code> | <code>—</code> | 运行实例。 |
| <code>cfg</code> | <code>F16Config \| None</code> | <code>None</code> | 与模型一致的配置，省略使用标称配置。 |
| <code>initial</code> | <code>F16InitialCondition</code> | <code>_INITIAL</code> | 有限 SI 主机初值，LEF 按此状态调度到稳态。 |
| <code>paths</code> | <code>F16Paths</code> | <code>_ROOT</code> | 物理实例路径，不由显示名称推测。 |

**返回**

| 类型           | 说明                               |
| -------------- | ---------------------------------- |
| <code>T</code> | 后端原生状态；不保证整机飞行配平。 |

> [!NOTE]
>
> 此入口在主机转换姿态并调度 LEF，不用于 tracing；可微初态直接用 model.x.build。

实现位置：`models/fr_f16/src/fr_f16/init.py:101`

<a id="build_ground_initial_state"></a>

### `build_ground_initial_state`

```python
def build_ground_initial_state(model: RuntimeInstance[T], cfg: F16Config, *, forward_speed_mps: float = 0.0, altitude_agl_m: float = 0.0, sink_rate_mps: float = 0.0, initial: F16InitialCondition = _INITIAL, paths: F16Paths = _ROOT) -> T
```

按跑道静态预压姿态构造地面滑跑或接地初值。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>RuntimeInstance[T]</code> | <code>—</code> | 运行实例。 |
| <code>cfg</code> | <code>F16Config</code> | <code>—</code> | 与模型一致的起落架与质量配置。 |
| <code>forward_speed_mps</code> | <code>float</code> | <code>0.0</code> | NED 正北水平速度，m/s，有限非负。 |
| <code>altitude_agl_m</code> | <code>float</code> | <code>0.0</code> | 在静态预压姿态上向上偏移的距离，m，有限非负。 |
| <code>sink_rate_mps</code> | <code>float</code> | <code>0.0</code> | NED Down 下降速度，m/s，有限非负。 |
| <code>initial</code> | <code>F16InitialCondition</code> | <code>_INITIAL</code> | 提供实际作动器初态，位置、姿态和速度由跑道条件覆盖。 |
| <code>paths</code> | <code>F16Paths</code> | <code>_ROOT</code> | 物理实例路径。 |

**返回**

| 类型           | 说明                                               |
| -------------- | -------------------------------------------------- |
| <code>T</code> | 后端原生状态；LEF 延用参考模型的零迎角地面初始化。 |

**异常**

| 类型                    | 说明                                 |
| ----------------------- | ------------------------------------ |
| <code>ValueError</code> | 速度、下降率或离地偏移非有限或为负。 |

实现位置：`models/fr_f16/src/fr_f16/init.py:165`

<a id="build_input"></a>

### `build_input`

```python
def build_input(model: RuntimeInstance[T], command: BuildValue[T] | None = None, *, dryden_noise: BuildValue[T] | None = None, sensor_noise: BuildValue[T] | None = None, paths: F16Paths = _ROOT) -> T
```

按路径打包 u/d/n，保持后端原生类型及可微语义。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>RuntimeInstance[T]</code> | <code>—</code> | 运行实例。 |
| <code>command</code> | <code>BuildValue[T] \| None</code> | <code>None</code> | 推力与三舵面，N/rad，省略使用标称初始控制。 |
| <code>dryden_noise</code> | <code>BuildValue[T] \| None</code> | <code>None</code> | 四路标准化 Dryden 激励，默认零。 |
| <code>sensor_noise</code> | <code>BuildValue[T] \| None</code> | <code>None</code> | 23 路标准化测量噪声，默认零。 |
| <code>paths</code> | <code>F16Paths</code> | <code>_ROOT</code> | 公开输入所在的路径根。 |

**返回**

| 类型           | 说明                                       |
| -------------- | ------------------------------------------ |
| <code>T</code> | 后端原生输入；其他实例输入保留声明默认值。 |

> [!NOTE]
>
> 不转 NumPy、不采样、不裁剪，可用于 JAX jit/vmap 与 CasADi SX/MX。调用方保证数值有限，形状由 SDK 校验，物理饱和由作动器处理。

实现位置：`models/fr_f16/src/fr_f16/init.py:132`

<a id="observation"></a>

### `Observation`

```python
class Observation(position_ned: tuple[float, float, float], velocity_ned: tuple[float, float, float], euler: tuple[float, float, float], rates_body: tuple[float, float, float], specific_force_body: tuple[float, float, float], alpha: float, beta: float, tas: float, qbar: float, control_actual: tuple[float, float, float, float])
```

23 路物理反馈的不可变主机视图。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>position_ned</code> | <code>tuple[float, float, float]</code> | NED 位置，m。 |
| <code>velocity_ned</code> | <code>tuple[float, float, float]</code> | NED 地速，m/s。 |
| <code>euler</code> | <code>tuple[float, float, float]</code> | roll/pitch/yaw，rad。 |
| <code>rates_body</code> | <code>tuple[float, float, float]</code> | FRD 角速度，rad/s。 |
| <code>specific_force_body</code> | <code>tuple[float, float, float]</code> | 排除重力的 FRD 比力，m/s²。 |
| <code>alpha</code> | <code>float</code> | 气动限幅后的迎角，rad。 |
| <code>beta</code> | <code>float</code> | 气动限幅后的侧滑角，rad。 |
| <code>tas</code> | <code>float</code> | 真空速，m/s。 |
| <code>qbar</code> | <code>float</code> | 动压，Pa。 |
| <code>control_actual</code> | <code>tuple[float, float, float, float]</code> | 实际作动器状态，N/rad/rad/rad。 |

<a id="observation-position_ned"></a>

#### `position_ned`

```python
position_ned: tuple[float, float, float]
```

实现位置：`models/fr_f16/src/fr_f16/init.py:232`

<a id="observation-velocity_ned"></a>

#### `velocity_ned`

```python
velocity_ned: tuple[float, float, float]
```

实现位置：`models/fr_f16/src/fr_f16/init.py:233`

<a id="observation-euler"></a>

#### `euler`

```python
euler: tuple[float, float, float]
```

实现位置：`models/fr_f16/src/fr_f16/init.py:234`

<a id="observation-rates_body"></a>

#### `rates_body`

```python
rates_body: tuple[float, float, float]
```

实现位置：`models/fr_f16/src/fr_f16/init.py:235`

<a id="observation-specific_force_body"></a>

#### `specific_force_body`

```python
specific_force_body: tuple[float, float, float]
```

实现位置：`models/fr_f16/src/fr_f16/init.py:236`

<a id="observation-alpha"></a>

#### `alpha`

```python
alpha: float
```

实现位置：`models/fr_f16/src/fr_f16/init.py:237`

<a id="observation-beta"></a>

#### `beta`

```python
beta: float
```

实现位置：`models/fr_f16/src/fr_f16/init.py:238`

<a id="observation-tas"></a>

#### `tas`

```python
tas: float
```

实现位置：`models/fr_f16/src/fr_f16/init.py:239`

<a id="observation-qbar"></a>

#### `qbar`

```python
qbar: float
```

实现位置：`models/fr_f16/src/fr_f16/init.py:240`

<a id="observation-control_actual"></a>

#### `control_actual`

```python
control_actual: tuple[float, float, float, float]
```

实现位置：`models/fr_f16/src/fr_f16/init.py:241`

<a id="observation-__init__"></a>

#### `__init__`

```python
def __init__(position_ned: tuple[float, float, float], velocity_ned: tuple[float, float, float], euler: tuple[float, float, float], rates_body: tuple[float, float, float], specific_force_body: tuple[float, float, float], alpha: float, beta: float, tas: float, qbar: float, control_actual: tuple[float, float, float, float]) -> None
```

实现位置：`models/fr_f16/src/fr_f16/init.py`

实现位置：`models/fr_f16/src/fr_f16/init.py:215`

<a id="read_observation"></a>

### `read_observation`

```python
def read_observation(model: RuntimeInstance[T], y: T, *, clean: bool = False, paths: F16Paths = _ROOT) -> Observation
```

在显式主机边界读取物理反馈。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>RuntimeInstance[T]</code> | <code>—</code> | 运行实例。 |
| <code>y</code> | <code>T</code> | <code>—</code> | 完整反馈向量。 |
| <code>clean</code> | <code>bool</code> | <code>False</code> | 读取无噪声向量，默认读取测量。 |
| <code>paths</code> | <code>F16Paths</code> | <code>_ROOT</code> | 公开反馈所在路径。 |

**返回**

| 类型                     | 说明                         |
| ------------------------ | ---------------------------- |
| <code>Observation</code> | 具有 SI 单位的主机物理观测。 |

实现位置：`models/fr_f16/src/fr_f16/init.py:244`
