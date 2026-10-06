# fr_gtm.system

> 本页由 `fr-docs gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

GTM 顶层接线，使用 NED 导航系与 FRD 机体系。

根系统只连接语义化的作动器、风、质量、气动、发动机、刚体与传感器组件；GTM 特有的表格与符号约定留在各自的 Block 内，标准库负责作动器与 6 自由度积分。

## 公开成员

| 名称 | 类型 | 定义位置 |
| --- | --- | --- |
| [`GTMSystem`](#gtmsystem) | 函数 | 本页 |
| [`build_ground_initial_state`](#build_ground_initial_state) | 函数 | 本页 |
| [`build_initial_state`](#build_initial_state) | 函数 | 本页 |

## 定义

<a id="gtmsystem"></a>

### `GTMSystem`

```python
def GTMSystem(cfg: GTMConfig = _DEFAULT_CONFIG) -> None
```

组装默认 25 状态 GTM 被控对象与固定 21 通道观测。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>GTMConfig</code> | <code>_DEFAULT_CONFIG</code> | GTM 配置，给出几何、发动机、作动器、传感器、气动表与地面接触 参数；<code>is_fullscale</code> 与 <code>mode</code> 在编译期决定派生数据。 |

> [!NOTE]
>
> 根输入 `u(4,)` 为 `[elevator_deg, aileron_deg, rudder_deg, throttle_percent]`，`d(4,)` 驱动四个 Dryden 滤波器，`n(21,)` 提供标准化传感器噪声。所有随机量都由外部输入，因此零输入下系统是确定性的。`feedback_y` 只含 17 个物理量，刻意不含四个指令遥测通道，便于在内层接入控制器。
>
> 前三个指令通道进入三通道一阶作动器，第四通道直接进入 `Engine` 的可配置油门滞后；油门不再经过作动器，因此 `Root::u[3]` 是命令油门， `Root::effective_throttle` 是滞后后的有效油门。

实现位置：`models/fr_gtm/src/fr_gtm/system.py:26`

<a id="build_ground_initial_state"></a>

### `build_ground_initial_state`

```python
def build_ground_initial_state(model: fr.CompiledModel[ArrayT], cfg: GTMConfig, *, forward_speed_mps: float = 0.0, altitude_agl_m: float = 0.0, sink_rate_mps: float = 0.0, throttle: float = 0.0) -> np.ndarray
```

构建跑道相对的地面滑行或接地初始状态。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>fr.CompiledModel[ArrayT]</code> | <code>—</code> | 编译后的 GTM 模型，提供 <code>x.build</code> 状态索引。 |
| <code>cfg</code> | <code>GTMConfig</code> | <code>—</code> | GTM 配置，提供地面接触点与参考重量，用于解算静态停机姿态。 |
| <code>forward_speed_mps</code> | <code>float</code> | <code>0.0</code> | 沿 NED 北向的水平速度，单位 m/s，须为有限非负值。 |
| <code>altitude_agl_m</code> | <code>float</code> | <code>0.0</code> | 离地高度，单位 m，须为有限非负值。 |
| <code>sink_rate_mps</code> | <code>float</code> | <code>0.0</code> | 沿 NED 下向的下降率，单位 m/s，须为有限非负值。 |
| <code>throttle</code> | <code>float</code> | <code>0.0</code> | 期望配平有效油门百分比，默认 0；调用方须把 <code>Root::u[3]</code> 也 设成同一个值。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>np.ndarray</code> | np.ndarray: 按所选发动机模型布局构造的浮点状态向量，姿态由静态地面姿态与 <code>altitude_agl_m</code> 决定，机体系速度由 NED 速度旋转得到。 |

**异常**

| 类型                    | 说明                                   |
| ----------------------- | -------------------------------------- |
| <code>ValueError</code> | 任一速度或高度参数非有限或为负时抛出。 |

> [!NOTE]
>
> `forward_speed_mps` 是水平速度，`sink_rate_mps` 是 NED 下向速度；两者在写入刚体状态前旋转到 FRD，因此带俯仰的停机姿态不会引入额外的爬升或下降率。`Root.engine::lag_state` 同样由 `trim_state(throttle)` 给出。

实现位置：`models/fr_gtm/src/fr_gtm/system.py:261`

<a id="build_initial_state"></a>

### `build_initial_state`

```python
def build_initial_state(model: fr.CompiledModel[ArrayT], cfg: GTMConfig = _DEFAULT_CONFIG, *, throttle: float = 0.0) -> np.ndarray
```

用完整路径构建默认的 25 元物理初始状态。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>fr.CompiledModel[ArrayT]</code> | <code>—</code> | 编译后的 GTM 模型，提供 <code>x.build</code> 状态索引。 |
| <code>cfg</code> | <code>GTMConfig</code> | <code>_DEFAULT_CONFIG</code> | GTM 配置，提供滞后矩阵以把 <code>throttle</code> 换算成配平一致的滞后状态。 |
| <code>throttle</code> | <code>float</code> | <code>0.0</code> | 期望配平有效油门百分比，默认 0；调用方须把 <code>Root::u[3]</code> 也 设成同一个值，否则起点不是配平点。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>np.ndarray</code> | np.ndarray: 按所选发动机模型布局构造的浮点状态向量，依次为 13 个刚体状态、3 个 作动器状态、1 或 2 个发动机滞后状态与 8 个 Dryden 成形滤波器状态， 四元数按标量在前排列。 |

> [!NOTE]
>
> 默认为机体系 50 m/s 前向速度，姿态与角速率为零，位置在 NED 原点。 `Root.engine::lag_state` 由 `cfg.engine.lag.trim_state(throttle)` 给出，不是零向量：把滞后状态置零会在起点制造一段推力暂态。

实现位置：`models/fr_gtm/src/fr_gtm/system.py:216`
