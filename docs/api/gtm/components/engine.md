# fr_gtm.components.engine

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

GTM 发动机：独立油门滞后、双发载荷与组装系统。

## 公开成员

| 名称 | 类型 | 定义位置 |
| --- | --- | --- |
| [`EngineConfig`](#engineconfig) | 类 | 本页 |
| [`EngineLoadsConfig`](#engineloadsconfig) | 类 | 本页 |
| [`FirstOrderThrottleLagConfig`](#firstorderthrottlelagconfig) | 类 | 本页 |
| [`JetCatThrottleLagConfig`](#jetcatthrottlelagconfig) | 类 | 本页 |
| [`Engine`](#engine) | 函数 | 本页 |
| [`EngineLoads`](#engineloads) | 函数 | 本页 |
| [`FirstOrderThrottleLag`](#firstorderthrottlelag) | 函数 | 本页 |
| [`JetCatThrottleLag`](#jetcatthrottlelag) | 函数 | 本页 |

## 定义

<a id="engineconfig"></a>

### `EngineConfig`

```python
class EngineConfig(BaseModel)
```

发动机组装配置：滞后模型与唯一的载荷参数快照。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>loads</code> | <code>EngineLoadsConfig</code> | 双发载荷配置，不再从顶层飞机配置隐式读取几何。 |
| <code>lag</code> | <code>FirstOrderThrottleLagConfig \| JetCatThrottleLagConfig</code> | 默认 τ=1.5 s 一阶滞后，可显式选择原始 JetCat 二阶模型。 |

<a id="engineconfig-model_config"></a>

#### `model_config`

```python
model_config = ConfigDict(frozen=True, extra='forbid')
```

组装配置不可重新赋值且拒绝未知字段；载荷设置必须位于 loads。

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:289`

<a id="engineconfig-loads"></a>

#### `loads`

```python
loads: EngineLoadsConfig
```

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:292`

<a id="engineconfig-lag"></a>

#### `lag`

```python
lag: FirstOrderThrottleLagConfig | JetCatThrottleLagConfig = FirstOrderThrottleLagConfig()
```

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:293`

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:281`

<a id="engineloadsconfig"></a>

### `EngineLoadsConfig`

```python
class EngineLoadsConfig(BaseModel)
```

GTM 双发推力与陀螺力矩配置。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>T_gain</code> | <code>float</code> | 推力增益，把模型推力换算为 N。 |
| <code>h_gain</code> | <code>float</code> | 角动量增益，单位 (kg·m²)/(slug·ft²)。 |
| <code>RPMref_gain</code> | <code>float</code> | 参考 RPM 缩放增益。 |
| <code>ram_drag_coeff</code> | <code>float</code> | 冲压阻力系数。 |
| <code>S</code> | <code>float</code> | 冲压阻力使用的参考机翼面积，单位 m²。 |
| <code>shaft_diameter</code> | <code>float</code> | 转轴直径，单位 ft，沿用源模型。 |
| <code>shaft_length</code> | <code>float</code> | 转轴长度，单位 ft，沿用源模型。 |
| <code>density</code> | <code>float</code> | 转轴材料密度，单位 slug/ft³。 |
| <code>thrust_coefficients</code> | <code>list[float]</code> | 由参考 RPM 计算推力的多项式系数，最高次在前。 |
| <code>throttle_coefficients</code> | <code>list[float]</code> | 由有效油门计算参考 RPM 的多项式系数，最高次在前。 |
| <code>engl_pos</code> | <code>tuple[float, ...]</code> | 左发安装位置，单位 m，机体三元素。 |
| <code>engr_pos</code> | <code>tuple[float, ...]</code> | 右发安装位置，单位 m，机体三元素。 |
| <code>engl_ang</code> | <code>tuple[float, ...]</code> | 左发 <code>[roll, pitch, yaw]</code> 安装角，单位 deg。 |
| <code>engr_ang</code> | <code>tuple[float, ...]</code> | 右发 <code>[roll, pitch, yaw]</code> 安装角，单位 deg。 |
| <code>cg_pos</code> | <code>tuple[float, ...]</code> | 重心相对机头位置，单位 m，机体三元素。 |

<a id="engineloadsconfig-model_config"></a>

#### `model_config`

```python
model_config = ConfigDict(frozen=True)
```

配置字段构造后不可重新赋值。

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:195`

<a id="engineloadsconfig-t_gain"></a>

#### `T_gain`

```python
T_gain: float = Force.lbf_to_n(40000.0 / 14.0)
```

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:198`

<a id="engineloadsconfig-h_gain"></a>

#### `h_gain`

```python
h_gain: float = 2693940.077776904
```

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:199`

<a id="engineloadsconfig-rpmref_gain"></a>

#### `RPMref_gain`

```python
RPMref_gain: float = 20000.0 / 123000.0
```

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:200`

<a id="engineloadsconfig-ram_drag_coeff"></a>

#### `ram_drag_coeff`

```python
ram_drag_coeff: float = 0.004
```

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:201`

<a id="engineloadsconfig-shaft_diameter"></a>

#### `shaft_diameter`

```python
shaft_diameter: float = 0.75 / 12.0
```

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:202`

<a id="engineloadsconfig-shaft_length"></a>

#### `shaft_length`

```python
shaft_length: float = 6.25 / 12.0
```

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:203`

<a id="engineloadsconfig-density"></a>

#### `density`

```python
density: float = 15.2
```

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:204`

<a id="engineloadsconfig-thrust_coefficients"></a>

#### `thrust_coefficients`

```python
thrust_coefficients: list[float] = [1.4847593013e-05, 0.0, 0.0, 0.412662356277121]
```

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:205`

<a id="engineloadsconfig-throttle_coefficients"></a>

#### `throttle_coefficients`

```python
throttle_coefficients: list[float] = [3.3035538475e-05, -0.008354385314499, 1.191126728328792, 31.51895984710167]
```

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:208`

<a id="engineloadsconfig-engl_pos"></a>

#### `engl_pos`

```python
engl_pos: tuple[float, ...] = (-23.969749090909094, -6.557818181818182, -3.560618181818182)
```

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:218`

<a id="engineloadsconfig-engr_pos"></a>

#### `engr_pos`

```python
engr_pos: tuple[float, ...] = (-23.969749090909094, 6.557818181818182, -3.560618181818182)
```

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:223`

<a id="engineloadsconfig-engl_ang"></a>

#### `engl_ang`

```python
engl_ang: tuple[float, ...] = (0.0, 1.98, 2.22)
```

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:228`

<a id="engineloadsconfig-engr_ang"></a>

#### `engr_ang`

```python
engr_ang: tuple[float, ...] = (0.0, 1.95, -1.18)
```

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:229`

<a id="engineloadsconfig-s"></a>

#### `S`

```python
S: float
```

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:231`

<a id="engineloadsconfig-cg_pos"></a>

#### `cg_pos`

```python
cg_pos: tuple[float, ...]
```

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:232`

<a id="engineloadsconfig-fullscale"></a>

#### `fullscale`

```python
def fullscale(*, S: float, cg_pos: tuple[float, ...]) -> EngineLoadsConfig
```

返回全尺寸载荷配置，面积与重心由调用方提供。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>S</code> | <code>float</code> | <code>—</code> | 参考机翼面积，单位 m²。 |
| <code>cg_pos</code> | <code>tuple[float, ...]</code> | <code>—</code> | 重心位置，单位 m，机体三元素。 |

**返回**

| 类型                           | 说明                   |
| ------------------------------ | ---------------------- |
| <code>EngineLoadsConfig</code> | 全尺寸发动机载荷配置。 |

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:234`

<a id="engineloadsconfig-subscale"></a>

#### `subscale`

```python
def subscale(*, S: float, cg_pos: tuple[float, ...]) -> EngineLoadsConfig
```

返回缩比载荷配置，面积与重心由调用方提供。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>S</code> | <code>float</code> | <code>—</code> | 参考机翼面积，单位 m²。 |
| <code>cg_pos</code> | <code>tuple[float, ...]</code> | <code>—</code> | 重心位置，单位 m，机体三元素。 |

**返回**

| 类型                           | 说明                 |
| ------------------------------ | -------------------- |
| <code>EngineLoadsConfig</code> | 缩比发动机载荷配置。 |

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:250`

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:174`

<a id="firstorderthrottlelagconfig"></a>

### `FirstOrderThrottleLagConfig`

```python
class FirstOrderThrottleLagConfig(BaseModel)
```

一阶有效油门滞后，默认时间常数为 1.5 s。

指令先限幅，再通过 `τ δ̇ = δ_c − δ` 驱动有效油门状态。全尺寸和缩比使用相同时间常数；这是可选近似模型，不是 JetCat 的辨识结果。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>model</code> | <code>Literal['first_order']</code> | 配置模型标识 <code>first_order</code>。 |
| <code>time_constant_s</code> | <code>float</code> | 正且有限的时间常数，单位 s。 |
| <code>command_lower</code> | <code>float</code> | 指令下限，单位 %。 |
| <code>command_upper</code> | <code>float</code> | 指令上限，单位 %。 |

<a id="firstorderthrottlelagconfig-model_config"></a>

#### `model_config`

```python
model_config = ConfigDict(frozen=True)
```

配置字段构造后不可重新赋值。

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:139`

<a id="firstorderthrottlelagconfig-model"></a>

#### `model`

```python
model: Literal['first_order'] = 'first_order'
```

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:142`

<a id="firstorderthrottlelagconfig-time_constant_s"></a>

#### `time_constant_s`

```python
time_constant_s: float = 1.5
```

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:144`

<a id="firstorderthrottlelagconfig-command_lower"></a>

#### `command_lower`

```python
command_lower: float = 0.0
```

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:145`

<a id="firstorderthrottlelagconfig-command_upper"></a>

#### `command_upper`

```python
command_upper: float = 100.0
```

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:146`

<a id="firstorderthrottlelagconfig-validate_limits"></a>

#### `validate_limits`

```python
def validate_limits() -> 'FirstOrderThrottleLagConfig'
```

校验指令下限低于上限。

**返回**

| 类型                                       | 说明             |
| ------------------------------------------ | ---------------- |
| <code>'FirstOrderThrottleLagConfig'</code> | 通过校验的配置。 |

**异常**

| 类型                    | 说明             |
| ----------------------- | ---------------- |
| <code>ValueError</code> | 下限不低于上限。 |

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:148`

<a id="firstorderthrottlelagconfig-trim_state"></a>

#### `trim_state`

```python
def trim_state(throttle: float) -> tuple[float]
```

返回指定有效油门的配平状态。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>throttle</code> | <code>float</code> | <code>—</code> | 有效油门百分比，应在配置的指令范围内。 |

**返回**

| 类型                      | 说明                           |
| ------------------------- | ------------------------------ |
| <code>tuple[float]</code> | 仅包含有效油门的一维状态元组。 |

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:162`

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:126`

<a id="jetcatthrottlelagconfig"></a>

### `JetCatThrottleLagConfig`

```python
class JetCatThrottleLagConfig(BaseModel)
```

原始 NASA 缩比 GTM 的 JetCat P70 二阶油门滞后。

状态空间为 `ẋ_e = (A x_e + B δ_c) / c`、`δ = C x_e`，其中 `δ_c` 是钳位后的油门指令百分比，`δ` 是有效油门百分比，`c` 是时间尺度系数。矩阵按行优先展开存放：`state_matrix` 是 `[a11, a12, a21, a22]`。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>model</code> | <code>Literal['second_order']</code> | 配置模型标识 <code>second_order</code>。 |
| <code>state_matrix</code> | <code>list[float]</code> | 状态矩阵 <code>A</code> 的行优先展开，四元素。 |
| <code>input_matrix</code> | <code>list[float]</code> | 输入矩阵 <code>B</code>，两元素。 |
| <code>output_matrix</code> | <code>list[float]</code> | 输出矩阵 <code>C</code>，两元素。 |
| <code>time_scale</code> | <code>float</code> | 时间尺度系数，必须为正；<code>A</code> 与 <code>B</code> 同时除以它。 |
| <code>command_lower</code> | <code>float</code> | 油门指令下限，单位 %。 |
| <code>command_upper</code> | <code>float</code> | 油门指令上限，单位 %，必须大于下限。 |

> [!NOTE]
>
> 默认矩阵取自 `gtm_design/gtm_design.slx` 的 `Left_Engine / Jetcat P70` `Throttle Lag` 子系统，直流增益为 1，因此静态映射的输入与输出都是有效油门百分比。`time_scale` 在 fullscale 与 scale 下都取 1，两侧滞后动态相同，不按几何扩比因子缩放。

<a id="jetcatthrottlelagconfig-model_config"></a>

#### `model_config`

```python
model_config = ConfigDict(frozen=True)
```

配置字段构造后不可重新赋值。

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:37`

<a id="jetcatthrottlelagconfig-model"></a>

#### `model`

```python
model: Literal['second_order'] = 'second_order'
```

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:40`

<a id="jetcatthrottlelagconfig-state_matrix"></a>

#### `state_matrix`

```python
state_matrix: list[float] = [-1.336, -0.7314, 1.0, 0.0]
```

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:42`

<a id="jetcatthrottlelagconfig-input_matrix"></a>

#### `input_matrix`

```python
input_matrix: list[float] = [1.0, 0.0]
```

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:45`

<a id="jetcatthrottlelagconfig-output_matrix"></a>

#### `output_matrix`

```python
output_matrix: list[float] = [-0.1474, 0.7314]
```

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:46`

<a id="jetcatthrottlelagconfig-time_scale"></a>

#### `time_scale`

```python
time_scale: float = 1.0
```

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:47`

<a id="jetcatthrottlelagconfig-command_lower"></a>

#### `command_lower`

```python
command_lower: float = 0.0
```

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:48`

<a id="jetcatthrottlelagconfig-command_upper"></a>

#### `command_upper`

```python
command_upper: float = 100.0
```

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:49`

<a id="jetcatthrottlelagconfig-validate_lag"></a>

#### `validate_lag`

```python
def validate_lag() -> 'JetCatThrottleLagConfig'
```

校验滞后矩阵形状、限幅关系与单位直流增益。

**返回**

| 类型                                   | 说明                 |
| -------------------------------------- | -------------------- |
| <code>'JetCatThrottleLagConfig'</code> | 通过校验的自身实例。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>ValueError</code> | 矩阵长度或有限性不合法、指令下限不低于上限、状态矩阵 奇异，或直流增益不为 1。 |

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:51`

<a id="jetcatthrottlelagconfig-trim_map"></a>

#### `trim_map`

```python
trim_map: tuple[float, float]
```

`-A⁻¹ B`：把有效油门映射到配平一致状态的两位向量。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>tuple[float, float]</code> | <code>(m1, m2)</code>，满足 <code>x_{e,★} = (m1, m2) · δ_★</code>。 |

**异常**

| 类型                    | 说明                           |
| ----------------------- | ------------------------------ |
| <code>ValueError</code> | 状态矩阵奇异，配平状态不唯一。 |

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:80`

<a id="jetcatthrottlelagconfig-dc_gain"></a>

#### `dc_gain`

```python
dc_gain: float
```

`C (-A⁻¹ B)`，二阶滞后从有效油门到有效油门的直流增益。

**返回**

| 类型               | 说明                                                  |
| ------------------ | ----------------------------------------------------- |
| <code>float</code> | 直流增益，必须为 1 才使有效油门在配平时等于指令油门。 |

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:98`

<a id="jetcatthrottlelagconfig-trim_state"></a>

#### `trim_state`

```python
def trim_state(throttle: float) -> tuple[float, float]
```

返回有效油门为 `throttle` 时的配平一致滞后状态。

把两个内部状态都置零会人为制造一段推力暂态，因此任何非零油门初值都必须用本函数给出 `x_{e,★}`。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>throttle</code> | <code>float</code> | <code>—</code> | 配平有效油门百分比。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>tuple[float, float]</code> | <code>x_{e,★} = -A⁻¹ B δ_★</code>，两位内部状态。 |

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:109`

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:14`

<a id="engine"></a>

### `Engine`

```python
def Engine(cfg: EngineConfig) -> None
```

选择油门滞后并连接无状态载荷，不在组装层重复物理公式。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>EngineConfig</code> | <code>—</code> | 滞后配置与双发载荷配置。 |

> [!NOTE]
>
> 状态路径为 Root.engine.lag::lag_state；初态使用 cfg.lag.trim_state(throttle)。默认一阶含 1 个状态，JetCat 二阶含 2 个状态；有效油门不作输出限幅。

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:477`

<a id="engineloads"></a>

### `EngineLoads`

```python
def EngineLoads(cfg: EngineLoadsConfig) -> None
```

无状态双发载荷，供连续反馈图将滞后状态与载荷求值分开。

输入为实际有效油门（百分点）、机体系角速率（rad/s）、当地压力比及动压（Pa）。它们决定当前推力、安装力矩和转子陀螺力矩；油门命令不直接参与当前载荷。Engine 系统直接复用此 Block，不新增发动机动态、不复制多项式或在下游重建推力。状态及命令限幅由调用方的滞后块拥有。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>EngineLoadsConfig</code> | <code>—</code> | 唯一的发动机载荷参数，含安装几何及参考面积。 |

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:298`

<a id="firstorderthrottlelag"></a>

### `FirstOrderThrottleLag`

```python
def FirstOrderThrottleLag(cfg: FirstOrderThrottleLagConfig) -> None
```

指令限幅后驱动一阶有效油门状态，不计算载荷。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>FirstOrderThrottleLagConfig</code> | <code>—</code> | 一阶时间常数与指令范围。 |

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:405`

<a id="jetcatthrottlelag"></a>

### `JetCatThrottleLag`

```python
def JetCatThrottleLag(cfg: JetCatThrottleLagConfig) -> None
```

保留原 JetCat P70 二阶矩阵、时间尺度与无输出限幅语义。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>JetCatThrottleLagConfig</code> | <code>—</code> | 二阶状态空间参数与指令范围。 |

实现位置：`models/fr_gtm/src/fr_gtm/components/engine.py:437`
