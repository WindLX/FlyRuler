# fr_evtol.config

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

FlyRuler eVTOL 模型的配置定义。

本模块只声明机体常量、控制限幅与初始条件，供执行机构与刚体方程装配使用；推进与气动力尚未接入，旋翼控制分配也还没有实现。公开量统一采用 SI 单位：位置 m、速度 m/s、姿态为 scalar-first 四元数、力 N、力矩 N·m。

## 公开成员

| 名称                                              | 类型 | 定义位置 |
| ------------------------------------------------- | ---- | -------- |
| [`eVTOLPlantConstants`](#evtolplantconstants)     | 类   | 本页     |
| [`eVTOLControlLimits`](#evtolcontrollimits)       | 类   | 本页     |
| [`eVTOLInitialCondition`](#evtolinitialcondition) | 类   | 本页     |
| [`eVTOLConfig`](#evtolconfig)                     | 类   | 本页     |

## 定义

<a id="evtolplantconstants"></a>

### `eVTOLPlantConstants`

```python
class eVTOLPlantConstants(BaseModel)
```

eVTOL 的质量、几何、惯量与推进常量，全部采用 SI 单位。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>mass</code> | <code>float</code> | 整机质量，单位 kg，默认 20.97。 |
| <code>b</code> | <code>float</code> | 机翼展长，单位 m，默认 2.930。 |
| <code>s</code> | <code>float</code> | 机翼参考面积，单位 m²，默认 0.97402。 |
| <code>c</code> | <code>float</code> | 平均气动弦长，单位 m，默认 0.341。 |
| <code>inertia</code> | <code>list[list[float]]</code> | 3×3 惯量张量，单位 kg·m²，对角项为 4.1/6.2/8.7；惯量积取 <code>Ixz = 0.1</code>，矩阵非对角元按航空惯例写成 <code>-Ixz = -0.1</code>，与 <code>fr_f16</code>、<code>fr_gtm</code> 的写法一致。 |
| <code>inertia_inv</code> | <code>list[list[float]]</code> | 3×3 惯量逆矩阵，单位 1/(kg·m²)；默认空列表，由 <code>model_post_init</code> 对 <code>inertia</code> 求逆后填入。 |
| <code>Cp</code> | <code>float</code> | 模型系数，无量纲，默认 2。 |
| <code>alpha0</code> | <code>float</code> | 迎角常量，单位 rad，默认 15°。 |
| <code>M</code> | <code>float</code> | 模型系数，无量纲，默认 30。 |
| <code>tau_eng</code> | <code>float</code> | 发动机一阶滞后时间常数，单位 s，默认 1/6。 |
| <code>D</code> | <code>list[float]</code> | 5 个旋翼的直径，单位 m，默认依次为 24/24/24/24/20 in 的换算值。 |
| <code>Tmax</code> | <code>list[float]</code> | 5 个旋翼的最大推力，单位 N，默认依次为 9.466/9.466/9.466/9.466/11.501 kgf 的换算值。 |
| <code>Tmin</code> | <code>list[float]</code> | 5 个旋翼的最小推力，单位 N，默认全为 0。 |
| <code>CT</code> | <code>list[float]</code> | 5 个旋翼的推力系数，无量纲，默认全为 0.9。 |
| <code>RPMMax</code> | <code>float \| None</code> | 最大转速，单位 rpm；默认 None 表示推进数据缺失、暂不可用。 |

> [!NOTE]
>
> `inertia_inv` 由 `model_post_init` 在构造时自动求逆填充；单独改写 `inertia` 会使两者不一致。
>
> `Tmax`/`Tmin` 直接以 N 给出，足以定义推力上下限；`CT` 与 `D` 是尚未接入的「转速→推力」路径所需的系数，`RPMMax = None` 表示该路径暂不可用。因此该字段组合自洽：直接读取 `Tmax`/`Tmin` 的消费者不依赖 `RPMMax`，只有走转速换算的消费者才需要显式设置 `RPMMax`。

<a id="evtolplantconstants-mass"></a>

#### `mass`

```python
mass: float = 20.97
```

实现位置：`models/fr_evtol/src/fr_evtol/config.py:49`

<a id="evtolplantconstants-b"></a>

#### `b`

```python
b: float = 2.93
```

实现位置：`models/fr_evtol/src/fr_evtol/config.py:50`

<a id="evtolplantconstants-s"></a>

#### `s`

```python
s: float = 0.97402
```

实现位置：`models/fr_evtol/src/fr_evtol/config.py:51`

<a id="evtolplantconstants-c"></a>

#### `c`

```python
c: float = 0.341
```

实现位置：`models/fr_evtol/src/fr_evtol/config.py:52`

<a id="evtolplantconstants-inertia"></a>

#### `inertia`

```python
inertia: list[list[float]] = [[4.1, 0.0, -0.1], [0.0, 6.2, 0.0], [-0.1, 0.0, 8.7]]
```

实现位置：`models/fr_evtol/src/fr_evtol/config.py:55`

<a id="evtolplantconstants-inertia_inv"></a>

#### `inertia_inv`

```python
inertia_inv: list[list[float]] = []
```

实现位置：`models/fr_evtol/src/fr_evtol/config.py:62`

<a id="evtolplantconstants-cp"></a>

#### `Cp`

```python
Cp: float = 2
```

实现位置：`models/fr_evtol/src/fr_evtol/config.py:63`

<a id="evtolplantconstants-alpha0"></a>

#### `alpha0`

```python
alpha0: float = Angle.deg_to_rad(15)
```

实现位置：`models/fr_evtol/src/fr_evtol/config.py:64`

<a id="evtolplantconstants-m"></a>

#### `M`

```python
M: float = 30
```

实现位置：`models/fr_evtol/src/fr_evtol/config.py:65`

<a id="evtolplantconstants-tau_eng"></a>

#### `tau_eng`

```python
tau_eng: float = 1 / 6
```

实现位置：`models/fr_evtol/src/fr_evtol/config.py:67`

<a id="evtolplantconstants-d"></a>

#### `D`

```python
D: list[float] = list(map(Length.in_to_m, [24.0, 24.0, 24.0, 24.0, 20.0]))
```

实现位置：`models/fr_evtol/src/fr_evtol/config.py:68`

<a id="evtolplantconstants-tmax"></a>

#### `Tmax`

```python
Tmax: list[float] = [9.466 * 9.8, 9.466 * 9.8, 9.466 * 9.8, 9.466 * 9.8, 11.501 * 9.8]
```

实现位置：`models/fr_evtol/src/fr_evtol/config.py:73`

<a id="evtolplantconstants-tmin"></a>

#### `Tmin`

```python
Tmin: list[float] = [0.0] * 5
```

实现位置：`models/fr_evtol/src/fr_evtol/config.py:82`

<a id="evtolplantconstants-ct"></a>

#### `CT`

```python
CT: list[float] = [0.9] * 5
```

实现位置：`models/fr_evtol/src/fr_evtol/config.py:83`

<a id="evtolplantconstants-rpmmax"></a>

#### `RPMMax`

```python
RPMMax: float | None = None
```

实现位置：`models/fr_evtol/src/fr_evtol/config.py:84`

<a id="evtolplantconstants-model_post_init"></a>

#### `model_post_init`

```python
def model_post_init(__context: object) -> None
```

在字段初始化后填充惯量逆矩阵。

> [!NOTE]
>
> 仅当 `inertia_inv` 为空时执行求逆，显式传入的 `inertia_inv` 不会被覆盖。

实现位置：`models/fr_evtol/src/fr_evtol/config.py:86`

实现位置：`models/fr_evtol/src/fr_evtol/config.py:15`

<a id="evtolcontrollimits"></a>

### `eVTOLControlLimits`

```python
class eVTOLControlLimits(BaseModel)
```

四通道控制限幅，顺序为 [thrust_N, ele_rad, ail_rad, rud_rad]。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>thrust_cmd_limit_top</code> | <code>float</code> | 推力指令上限，单位 N，默认取 5 台旋翼最大推力之和 <code>sum(Tmax)</code> ≈ 483.8 N，对应推重比约 2.35。 |
| <code>thrust_cmd_limit_bottom</code> | <code>float</code> | 推力指令下限，单位 N，默认取 5 台旋翼最小推力之和 <code>sum(Tmin)</code> = 0 N。 |
| <code>thrust_rate_limit</code> | <code>float</code> | 推力变化速率上限，单位 N/s，默认取 2 倍整机最大推力 （≈ 967.6 N/s），即约 0.5 s 走完 0→满推。 |
| <code>ele_cmd_limit_top</code> | <code>float</code> | 升降舵偏度上限，单位 rad，默认 25°。 |
| <code>ele_cmd_limit_bottom</code> | <code>float</code> | 升降舵偏度下限，单位 rad，默认 -25°。 |
| <code>ele_rate_limit</code> | <code>float</code> | 升降舵偏转速率上限，单位 rad/s，默认 60°/s。 |
| <code>ail_cmd_limit_top</code> | <code>float</code> | 副翼偏度上限，单位 rad，默认 21.5°。 |
| <code>ail_cmd_limit_bottom</code> | <code>float</code> | 副翼偏度下限，单位 rad，默认 -21.5°。 |
| <code>ail_rate_limit</code> | <code>float</code> | 副翼偏转速率上限，单位 rad/s，默认 80°/s。 |
| <code>rud_cmd_limit_top</code> | <code>float</code> | 方向舵偏度上限，单位 rad，默认 30°。 |
| <code>rud_cmd_limit_bottom</code> | <code>float</code> | 方向舵偏度下限，单位 rad，默认 -30°。 |
| <code>rud_rate_limit</code> | <code>float</code> | 方向舵偏转速率上限，单位 rad/s，默认 120°/s。 |
| <code>alpha_limit_top</code> | <code>float</code> | 迎角上限，单位 rad，默认 45°。 |
| <code>alpha_limit_bottom</code> | <code>float</code> | 迎角下限，单位 rad，默认 -20°。 |
| <code>beta_limit_top</code> | <code>float</code> | 侧滑角上限，单位 rad，默认 30°。 |
| <code>beta_limit_bottom</code> | <code>float</code> | 侧滑角下限，单位 rad，默认 -30°。 |

> [!NOTE]
>
> 推力通道已按 `eVTOLPlantConstants` 的 20.97 kg 机体与 5 台旋翼推力重新标定：上限取 `sum(Tmax)`（推重比约 2.35），下限取 `sum(Tmin)`，速率上限取 2 倍最大推力每秒。升降舵、副翼与方向舵的角度限幅与 `gains` 仍沿用 F16 示例初值；本机尚无气动舵面数据，暂不改动。

<a id="evtolcontrollimits-thrust_cmd_limit_top"></a>

#### `thrust_cmd_limit_top`

```python
thrust_cmd_limit_top: float = (4.0 * 9.466 + 11.501) * 9.8
```

实现位置：`models/fr_evtol/src/fr_evtol/config.py:130`

<a id="evtolcontrollimits-thrust_cmd_limit_bottom"></a>

#### `thrust_cmd_limit_bottom`

```python
thrust_cmd_limit_bottom: float = 0.0
```

实现位置：`models/fr_evtol/src/fr_evtol/config.py:131`

<a id="evtolcontrollimits-thrust_rate_limit"></a>

#### `thrust_rate_limit`

```python
thrust_rate_limit: float = 2.0 * (4.0 * 9.466 + 11.501) * 9.8
```

实现位置：`models/fr_evtol/src/fr_evtol/config.py:132`

<a id="evtolcontrollimits-ele_cmd_limit_top"></a>

#### `ele_cmd_limit_top`

```python
ele_cmd_limit_top: float = np.deg2rad(25.0)
```

实现位置：`models/fr_evtol/src/fr_evtol/config.py:133`

<a id="evtolcontrollimits-ele_cmd_limit_bottom"></a>

#### `ele_cmd_limit_bottom`

```python
ele_cmd_limit_bottom: float = np.deg2rad(-25.0)
```

实现位置：`models/fr_evtol/src/fr_evtol/config.py:134`

<a id="evtolcontrollimits-ele_rate_limit"></a>

#### `ele_rate_limit`

```python
ele_rate_limit: float = np.deg2rad(60.0)
```

实现位置：`models/fr_evtol/src/fr_evtol/config.py:135`

<a id="evtolcontrollimits-ail_cmd_limit_top"></a>

#### `ail_cmd_limit_top`

```python
ail_cmd_limit_top: float = np.deg2rad(21.5)
```

实现位置：`models/fr_evtol/src/fr_evtol/config.py:136`

<a id="evtolcontrollimits-ail_cmd_limit_bottom"></a>

#### `ail_cmd_limit_bottom`

```python
ail_cmd_limit_bottom: float = np.deg2rad(-21.5)
```

实现位置：`models/fr_evtol/src/fr_evtol/config.py:137`

<a id="evtolcontrollimits-ail_rate_limit"></a>

#### `ail_rate_limit`

```python
ail_rate_limit: float = np.deg2rad(80.0)
```

实现位置：`models/fr_evtol/src/fr_evtol/config.py:138`

<a id="evtolcontrollimits-rud_cmd_limit_top"></a>

#### `rud_cmd_limit_top`

```python
rud_cmd_limit_top: float = np.deg2rad(30.0)
```

实现位置：`models/fr_evtol/src/fr_evtol/config.py:139`

<a id="evtolcontrollimits-rud_cmd_limit_bottom"></a>

#### `rud_cmd_limit_bottom`

```python
rud_cmd_limit_bottom: float = np.deg2rad(-30.0)
```

实现位置：`models/fr_evtol/src/fr_evtol/config.py:140`

<a id="evtolcontrollimits-rud_rate_limit"></a>

#### `rud_rate_limit`

```python
rud_rate_limit: float = np.deg2rad(120.0)
```

实现位置：`models/fr_evtol/src/fr_evtol/config.py:141`

<a id="evtolcontrollimits-alpha_limit_top"></a>

#### `alpha_limit_top`

```python
alpha_limit_top: float = np.deg2rad(45.0)
```

实现位置：`models/fr_evtol/src/fr_evtol/config.py:142`

<a id="evtolcontrollimits-alpha_limit_bottom"></a>

#### `alpha_limit_bottom`

```python
alpha_limit_bottom: float = np.deg2rad(-20.0)
```

实现位置：`models/fr_evtol/src/fr_evtol/config.py:143`

<a id="evtolcontrollimits-beta_limit_top"></a>

#### `beta_limit_top`

```python
beta_limit_top: float = np.deg2rad(30.0)
```

实现位置：`models/fr_evtol/src/fr_evtol/config.py:144`

<a id="evtolcontrollimits-beta_limit_bottom"></a>

#### `beta_limit_bottom`

```python
beta_limit_bottom: float = np.deg2rad(-30.0)
```

实现位置：`models/fr_evtol/src/fr_evtol/config.py:145`

<a id="evtolcontrollimits-lower"></a>

#### `lower`

```python
lower: list[float]
```

四通道控制下限 [thrust_N, ele_rad, ail_rad, rud_rad]。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>list[float]</code> | 长度为 4 的下限列表，单位依次为 N、rad、rad、rad。 |

实现位置：`models/fr_evtol/src/fr_evtol/config.py:148`

<a id="evtolcontrollimits-upper"></a>

#### `upper`

```python
upper: list[float]
```

四通道控制上限 [thrust_N, ele_rad, ail_rad, rud_rad]。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>list[float]</code> | 长度为 4 的上限列表，单位依次为 N、rad、rad、rad。 |

实现位置：`models/fr_evtol/src/fr_evtol/config.py:162`

<a id="evtolcontrollimits-rates"></a>

#### `rates`

```python
rates: list[float]
```

四通道控制速率上限。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>list[float]</code> | 长度为 4 的列表，单位依次为 N/s、rad/s、rad/s、rad/s。 |

实现位置：`models/fr_evtol/src/fr_evtol/config.py:176`

<a id="evtolcontrollimits-gains"></a>

#### `gains`

```python
gains: list[float]
```

执行机构四通道增益。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>list[float]</code> | 固定为 [1.0, 20.2, 20.2, 20.2] 的增益列表，沿用 F16 示例初值， |
| <code>list[float]</code> | 尚未针对 eVTOL 标定。 |

实现位置：`models/fr_evtol/src/fr_evtol/config.py:190`

实现位置：`models/fr_evtol/src/fr_evtol/config.py:97`

<a id="evtolinitialcondition"></a>

### `eVTOLInitialCondition`

```python
class eVTOLInitialCondition(BaseModel)
```

默认初始条件，SI 单位，按 20.97 kg 级 eVTOL 地面静止设定。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>pos_ned</code> | <code>list[float]</code> | NED 位置，单位 m，默认 [0, 0, 0]，即 NED 原点（地面）。 |
| <code>vel_body</code> | <code>list[float]</code> | 机体系速度，单位 m/s，默认全为 0，即静止。 |
| <code>euler</code> | <code>list[float]</code> | 欧拉角 [roll, pitch, yaw]，单位 rad，默认全为 0。 |
| <code>omega_body</code> | <code>list[float]</code> | 机体系角速度 [p, q, r]，单位 rad/s，默认全为 0。 |
| <code>control</code> | <code>list[float]</code> | 初始控制量 [thrust_N, ele_rad, ail_rad, rud_rad]，默认 [m·g, 0, 0, 0]，即约 205.5 N 的悬停推力。 |

> [!NOTE]
>
> `control[0]` 取悬停推力 `m * g = 20.97 × 9.8 ≈ 205.5 N`，与 `eVTOLPlantConstants` 的质量默认值一致；本机不沿用 F16 的 10000 ft、500 ft·s⁻¹ 巡航初值。

<a id="evtolinitialcondition-pos_ned"></a>

#### `pos_ned`

```python
pos_ned: list[float] = [0.0, 0.0, 0.0]
```

实现位置：`models/fr_evtol/src/fr_evtol/config.py:217`

<a id="evtolinitialcondition-vel_body"></a>

#### `vel_body`

```python
vel_body: list[float] = [0.0, 0.0, 0.0]
```

实现位置：`models/fr_evtol/src/fr_evtol/config.py:218`

<a id="evtolinitialcondition-euler"></a>

#### `euler`

```python
euler: list[float] = [0.0, 0.0, 0.0]
```

实现位置：`models/fr_evtol/src/fr_evtol/config.py:219`

<a id="evtolinitialcondition-omega_body"></a>

#### `omega_body`

```python
omega_body: list[float] = [0.0, 0.0, 0.0]
```

实现位置：`models/fr_evtol/src/fr_evtol/config.py:220`

<a id="evtolinitialcondition-control"></a>

#### `control`

```python
control: list[float] = [20.97 * 9.8, 0.0, 0.0, 0.0]
```

实现位置：`models/fr_evtol/src/fr_evtol/config.py:221`

<a id="evtolinitialcondition-quat"></a>

#### `quat`

```python
quat: list[float]
```

由 `euler` 按 ZYX 顺序换算的 scalar-first 四元数。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>list[float]</code> | 长度为 4 的列表 [w, x, y, z]，由 [roll, pitch, yaw] 得到。 |

实现位置：`models/fr_evtol/src/fr_evtol/config.py:224`

实现位置：`models/fr_evtol/src/fr_evtol/config.py:200`

<a id="evtolconfig"></a>

### `eVTOLConfig`

```python
class eVTOLConfig(BaseModel)
```

eVTOL 顶层配置，汇总常量、限幅与初始条件。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>constants</code> | <code>eVTOLPlantConstants</code> | 机体与推进常量，默认取 <code>eVTOLPlantConstants</code>。 |
| <code>limits</code> | <code>eVTOLControlLimits</code> | 四通道控制限幅，默认取 <code>eVTOLControlLimits</code>。 |
| <code>initial</code> | <code>eVTOLInitialCondition</code> | 初始条件，默认取 <code>eVTOLInitialCondition</code>。 |

<a id="evtolconfig-constants"></a>

#### `constants`

```python
constants: eVTOLPlantConstants = eVTOLPlantConstants()
```

实现位置：`models/fr_evtol/src/fr_evtol/config.py:251`

<a id="evtolconfig-limits"></a>

#### `limits`

```python
limits: eVTOLControlLimits = eVTOLControlLimits()
```

实现位置：`models/fr_evtol/src/fr_evtol/config.py:252`

<a id="evtolconfig-initial"></a>

#### `initial`

```python
initial: eVTOLInitialCondition = eVTOLInitialCondition()
```

实现位置：`models/fr_evtol/src/fr_evtol/config.py:253`

<a id="evtolconfig-default"></a>

#### `default`

```python
def default() -> 'eVTOLConfig'
```

构造一份各字段均取默认值的配置。

**返回**

| 类型                       | 说明                                 |
| -------------------------- | ------------------------------------ |
| <code>'eVTOLConfig'</code> | 新的 <code>eVTOLConfig</code> 实例。 |

实现位置：`models/fr_evtol/src/fr_evtol/config.py:255`

实现位置：`models/fr_evtol/src/fr_evtol/config.py:242`
