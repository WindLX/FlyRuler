# fr_gtm.system

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

GTM 顶层接线，使用 NED 导航系与 FRD 机体系。

根系统只连接语义化的作动器、风、质量、气动、发动机、刚体与传感器组件；GTM 特有的表格与符号约定留在各自的 Block 内，标准库负责作动器与 6 自由度积分。

## 公开成员

| 名称 | 类型 | 定义位置 |
| --- | --- | --- |
| [`GTMSystem`](#gtmsystem) | 函数 | 本页 |
| [`build_initial_state`](#build_initial_state) | 函数 | 本页 |
| [`build_ground_initial_state`](#build_ground_initial_state) | 函数 | 本页 |

## 定义

<a id="gtmsystem"></a>

### `GTMSystem`

```python
def GTMSystem(cfg: GTMConfig = _DEFAULT_CONFIG) -> None
```

组装 25 状态 GTM 被控对象与固定 21 通道观测。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>GTMConfig</code> | <code>_DEFAULT_CONFIG</code> | GTM 配置，给出几何、发动机、作动器、传感器、气动表与地面接触 参数；<code>is_fullscale</code> 与 <code>mode</code> 在编译期决定派生数据。 |

> [!NOTE]
>
> 根输入 `u(4,)` 为 `[elevator_deg, aileron_deg, rudder_deg, throttle_percent]`，`d(4,)` 驱动四个 Dryden 滤波器，`n(21,)` 提供标准化传感器噪声。所有随机量都由外部输入，因此零输入下系统是确定性的。`feedback_y` 只含 17 个物理量，刻意不含四个作动器指令遥测通道，便于在内层接入控制器。

实现位置：`models/fr_gtm/src/fr_gtm/system.py:28`

<a id="build_initial_state"></a>

### `build_initial_state`

```python
def build_initial_state(model: fr.CompiledModel[Any], cfg: GTMConfig = _DEFAULT_CONFIG) -> np.ndarray
```

用完整路径构建默认的 25 元物理初始状态。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>fr.CompiledModel[Any]</code> | <code>—</code> | 编译后的 GTM 模型，提供 <code>x.build</code> 状态索引。 |
| <code>cfg</code> | <code>GTMConfig</code> | <code>_DEFAULT_CONFIG</code> | GTM 配置；当前实现不读取该参数，保留它是为了统一调用签名。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>np.ndarray</code> | np.ndarray: 长度为 25 的浮点状态向量，依次为 13 个刚体状态、4 个 作动器状态与 8 个 Dryden 成形滤波器状态，四元数按标量在前排列。 |

> [!NOTE]
>
> 默认为机体系 50 m/s 前向速度，姿态与角速率为零，位置在 NED 原点。

实现位置：`models/fr_gtm/src/fr_gtm/system.py:201`

<a id="build_ground_initial_state"></a>

### `build_ground_initial_state`

```python
def build_ground_initial_state(model: fr.CompiledModel[Any], cfg: GTMConfig, *, forward_speed_mps: float = 0.0, altitude_agl_m: float = 0.0, sink_rate_mps: float = 0.0) -> np.ndarray
```

构建跑道相对的地面滑行或接地初始状态。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>fr.CompiledModel[Any]</code> | <code>—</code> | 编译后的 GTM 模型，提供 <code>x.build</code> 状态索引。 |
| <code>cfg</code> | <code>GTMConfig</code> | <code>—</code> | GTM 配置，提供地面接触点与参考重量，用于解算静态停机姿态。 |
| <code>forward_speed_mps</code> | <code>float</code> | <code>0.0</code> | 沿 NED 北向的水平速度，单位 m/s，须为有限非负值。 |
| <code>altitude_agl_m</code> | <code>float</code> | <code>0.0</code> | 离地高度，单位 m，须为有限非负值。 |
| <code>sink_rate_mps</code> | <code>float</code> | <code>0.0</code> | 沿 NED 下向的下降率，单位 m/s，须为有限非负值。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>np.ndarray</code> | np.ndarray: 长度为 25 的浮点状态向量，姿态由静态地面姿态与 <code>altitude_agl_m</code> 决定，机体系速度由 NED 速度旋转得到。 |

**异常**

| 类型                    | 说明                                   |
| ----------------------- | -------------------------------------- |
| <code>ValueError</code> | 任一速度或高度参数非有限或为负时抛出。 |

> [!NOTE]
>
> `forward_speed_mps` 是水平速度，`sink_rate_mps` 是 NED 下向速度；两者在写入刚体状态前旋转到 FRD，因此带俯仰的停机姿态不会引入额外的爬升或下降率。

实现位置：`models/fr_gtm/src/fr_gtm/system.py:239`
