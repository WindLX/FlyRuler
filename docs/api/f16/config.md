# fr_f16.config

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

SI、NED/FRD 的 FlyRuler F-16 模型校验配置。

所有公开量使用 SI 单位。HIFI 表保留原始 NASA/pyf16 坐标轴与单位，只在气动查表边界做换算。运行时风、传感器噪声和不确定度输入都是确定性的：调用方显式提供标准化样本或相对扰动。

## 公开成员

| 名称                                            | 类型 | 定义位置 |
| ----------------------------------------------- | ---- | -------- |
| [`F16AtmosphereModel`](#f16atmospheremodel)     | 属性 | 本页     |
| [`F16Config`](#f16config)                       | 类   | 本页     |
| [`F16ControlLimits`](#f16controllimits)         | 类   | 本页     |
| [`F16InitialCondition`](#f16initialcondition)   | 类   | 本页     |
| [`F16PlantConstants`](#f16plantconstants)       | 类   | 本页     |
| [`F16SensorNoiseConfig`](#f16sensornoiseconfig) | 类   | 本页     |
| [`F16UncertaintyConfig`](#f16uncertaintyconfig) | 类   | 本页     |
| [`F16WindConfig`](#f16windconfig)               | 类   | 本页     |

## 定义

<a id="f16atmospheremodel"></a>

### `F16AtmosphereModel`

```python
F16AtmosphereModel = Literal['pyf16', 'atmos76']
```

大气模型选择：`pyf16` 复刻源模型实现，`atmos76` 使用 US Standard 1976。

实现位置：`models/fr_f16/src/fr_f16/config.py:27`

<a id="f16config"></a>

### `F16Config`

```python
class F16Config(BaseModel)
```

按物理子系统分组的顶层配置。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>constants</code> | <code>F16PlantConstants</code> | 标称刚体与气动参考常数。 |
| <code>limits</code> | <code>F16ControlLimits</code> | 控制限幅与速率。 |
| <code>initial</code> | <code>F16InitialCondition</code> | 默认初始条件。 |
| <code>wind</code> | <code>F16WindConfig</code> | 风与 Dryden 配置。 |
| <code>ground</code> | <code>GroundContactConfig</code> | 地面接触配置，默认按 JSBSim F-16A 起落架数据换算。 |
| <code>uncertainty</code> | <code>F16UncertaintyConfig</code> | 相对不确定度上界。 |
| <code>sensor_noise</code> | <code>F16SensorNoiseConfig</code> | 23 通道传感器噪声尺度。 |
| <code>atmosphere</code> | <code>F16AtmosphereModel</code> | 空气数据模型，<code>"pyf16"</code>（默认）或 <code>"atmos76"</code>。 |

<a id="f16config-constants"></a>

#### `constants`

```python
constants: F16PlantConstants = F16PlantConstants()
```

实现位置：`models/fr_f16/src/fr_f16/config.py:389`

<a id="f16config-limits"></a>

#### `limits`

```python
limits: F16ControlLimits = F16ControlLimits()
```

实现位置：`models/fr_f16/src/fr_f16/config.py:390`

<a id="f16config-initial"></a>

#### `initial`

```python
initial: F16InitialCondition = F16InitialCondition()
```

实现位置：`models/fr_f16/src/fr_f16/config.py:391`

<a id="f16config-wind"></a>

#### `wind`

```python
wind: F16WindConfig = F16WindConfig()
```

实现位置：`models/fr_f16/src/fr_f16/config.py:392`

<a id="f16config-ground"></a>

#### `ground`

```python
ground: GroundContactConfig = _build_ground_config(F16PlantConstants())
```

实现位置：`models/fr_f16/src/fr_f16/config.py:393`

<a id="f16config-uncertainty"></a>

#### `uncertainty`

```python
uncertainty: F16UncertaintyConfig = F16UncertaintyConfig()
```

实现位置：`models/fr_f16/src/fr_f16/config.py:396`

<a id="f16config-sensor_noise"></a>

#### `sensor_noise`

```python
sensor_noise: F16SensorNoiseConfig = F16SensorNoiseConfig()
```

实现位置：`models/fr_f16/src/fr_f16/config.py:397`

<a id="f16config-atmosphere"></a>

#### `atmosphere`

```python
atmosphere: F16AtmosphereModel = 'pyf16'
```

实现位置：`models/fr_f16/src/fr_f16/config.py:398`

<a id="f16config-default"></a>

#### `default`

```python
def default(*, enable_ground: bool = False) -> 'F16Config'
```

返回默认配置，可选择启用地面接触。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>enable_ground</code> | <code>bool</code> | <code>False</code> | 为 <code>True</code> 时把 <code>ground.enabled</code> 置为真。 |

**返回**

| 类型                     | 说明                                 |
| ------------------------ | ------------------------------------ |
| <code>'F16Config'</code> | 新建的 <code>F16Config</code> 实例。 |

实现位置：`models/fr_f16/src/fr_f16/config.py:406`

实现位置：`models/fr_f16/src/fr_f16/config.py:375`

<a id="f16controllimits"></a>

### `F16ControlLimits`

```python
class F16ControlLimits(BaseModel)
```

SI 单位的控制限幅 `[thrust_N, ele_rad, ail_rad, rud_rad]`。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>thrust_cmd_limit_top</code> | <code>float</code> | 推力上限 <code>[N]</code>。 |
| <code>thrust_cmd_limit_bottom</code> | <code>float</code> | 推力下限 <code>[N]</code>。 |
| <code>thrust_rate_limit</code> | <code>float</code> | 推力变化率上限 <code>[N/s]</code>。 |
| <code>ele_cmd_limit_top</code> | <code>float</code> | 升降舵上限 <code>[rad]</code>。 |
| <code>ele_cmd_limit_bottom</code> | <code>float</code> | 升降舵下限 <code>[rad]</code>。 |
| <code>ele_rate_limit</code> | <code>float</code> | 升降舵速率上限 <code>[rad/s]</code>。 |
| <code>ail_cmd_limit_top</code> | <code>float</code> | 副翼上限 <code>[rad]</code>。 |
| <code>ail_cmd_limit_bottom</code> | <code>float</code> | 副翼下限 <code>[rad]</code>。 |
| <code>ail_rate_limit</code> | <code>float</code> | 副翼速率上限 <code>[rad/s]</code>。 |
| <code>rud_cmd_limit_top</code> | <code>float</code> | 方向舵上限 <code>[rad]</code>。 |
| <code>rud_cmd_limit_bottom</code> | <code>float</code> | 方向舵下限 <code>[rad]</code>。 |
| <code>rud_rate_limit</code> | <code>float</code> | 方向舵速率上限 <code>[rad/s]</code>。 |
| <code>alpha_limit_top</code> | <code>float</code> | 气动迎角上限 <code>[rad]</code>。 |
| <code>alpha_limit_bottom</code> | <code>float</code> | 迎角下限 <code>[rad]</code>。 |
| <code>beta_limit_top</code> | <code>float</code> | 侧滑角上限 <code>[rad]</code>。 |
| <code>beta_limit_bottom</code> | <code>float</code> | 侧滑角下限 <code>[rad]</code>。 |
| <code>lower</code> | <code>list[float]</code> | 四通道位置下限打包 <code>[N, rad, rad, rad]</code>。 |
| <code>upper</code> | <code>list[float]</code> | 四通道位置上限打包 <code>[N, rad, rad, rad]</code>。 |
| <code>rates</code> | <code>list[float]</code> | 四通道速率上限打包 <code>[N/s, rad/s, rad/s, rad/s]</code>。 |
| <code>gains</code> | <code>list[float]</code> | 四通道一阶执行机构增益打包。 |

<a id="f16controllimits-thrust_cmd_limit_top"></a>

#### `thrust_cmd_limit_top`

```python
thrust_cmd_limit_top: float = Force.lbf_to_n(19000.0)
```

实现位置：`models/fr_f16/src/fr_f16/config.py:116`

<a id="f16controllimits-thrust_cmd_limit_bottom"></a>

#### `thrust_cmd_limit_bottom`

```python
thrust_cmd_limit_bottom: float = Force.lbf_to_n(1000.0)
```

实现位置：`models/fr_f16/src/fr_f16/config.py:117`

<a id="f16controllimits-thrust_rate_limit"></a>

#### `thrust_rate_limit`

```python
thrust_rate_limit: float = Force.lbf_to_n(10000.0)
```

实现位置：`models/fr_f16/src/fr_f16/config.py:118`

<a id="f16controllimits-ele_cmd_limit_top"></a>

#### `ele_cmd_limit_top`

```python
ele_cmd_limit_top: float = np.deg2rad(25.0)
```

实现位置：`models/fr_f16/src/fr_f16/config.py:119`

<a id="f16controllimits-ele_cmd_limit_bottom"></a>

#### `ele_cmd_limit_bottom`

```python
ele_cmd_limit_bottom: float = np.deg2rad(-25.0)
```

实现位置：`models/fr_f16/src/fr_f16/config.py:120`

<a id="f16controllimits-ele_rate_limit"></a>

#### `ele_rate_limit`

```python
ele_rate_limit: float = np.deg2rad(60.0)
```

实现位置：`models/fr_f16/src/fr_f16/config.py:121`

<a id="f16controllimits-ail_cmd_limit_top"></a>

#### `ail_cmd_limit_top`

```python
ail_cmd_limit_top: float = np.deg2rad(21.5)
```

实现位置：`models/fr_f16/src/fr_f16/config.py:122`

<a id="f16controllimits-ail_cmd_limit_bottom"></a>

#### `ail_cmd_limit_bottom`

```python
ail_cmd_limit_bottom: float = np.deg2rad(-21.5)
```

实现位置：`models/fr_f16/src/fr_f16/config.py:123`

<a id="f16controllimits-ail_rate_limit"></a>

#### `ail_rate_limit`

```python
ail_rate_limit: float = np.deg2rad(80.0)
```

实现位置：`models/fr_f16/src/fr_f16/config.py:124`

<a id="f16controllimits-rud_cmd_limit_top"></a>

#### `rud_cmd_limit_top`

```python
rud_cmd_limit_top: float = np.deg2rad(30.0)
```

实现位置：`models/fr_f16/src/fr_f16/config.py:125`

<a id="f16controllimits-rud_cmd_limit_bottom"></a>

#### `rud_cmd_limit_bottom`

```python
rud_cmd_limit_bottom: float = np.deg2rad(-30.0)
```

实现位置：`models/fr_f16/src/fr_f16/config.py:126`

<a id="f16controllimits-rud_rate_limit"></a>

#### `rud_rate_limit`

```python
rud_rate_limit: float = np.deg2rad(120.0)
```

实现位置：`models/fr_f16/src/fr_f16/config.py:127`

<a id="f16controllimits-alpha_limit_top"></a>

#### `alpha_limit_top`

```python
alpha_limit_top: float = np.deg2rad(45.0)
```

实现位置：`models/fr_f16/src/fr_f16/config.py:128`

<a id="f16controllimits-alpha_limit_bottom"></a>

#### `alpha_limit_bottom`

```python
alpha_limit_bottom: float = np.deg2rad(-20.0)
```

实现位置：`models/fr_f16/src/fr_f16/config.py:129`

<a id="f16controllimits-beta_limit_top"></a>

#### `beta_limit_top`

```python
beta_limit_top: float = np.deg2rad(30.0)
```

实现位置：`models/fr_f16/src/fr_f16/config.py:130`

<a id="f16controllimits-beta_limit_bottom"></a>

#### `beta_limit_bottom`

```python
beta_limit_bottom: float = np.deg2rad(-30.0)
```

实现位置：`models/fr_f16/src/fr_f16/config.py:131`

<a id="f16controllimits-lower"></a>

#### `lower`

```python
lower: list[float]
```

返回四通道位置下限 `[N, rad, rad, rad]`。

**返回**

| 类型                     | 说明                                         |
| ------------------------ | -------------------------------------------- |
| <code>list[float]</code> | 顺序为推力、升降舵、副翼、方向舵的下限列表。 |

实现位置：`models/fr_f16/src/fr_f16/config.py:134`

<a id="f16controllimits-upper"></a>

#### `upper`

```python
upper: list[float]
```

返回四通道位置上限 `[N, rad, rad, rad]`。

**返回**

| 类型                     | 说明                                         |
| ------------------------ | -------------------------------------------- |
| <code>list[float]</code> | 顺序为推力、升降舵、副翼、方向舵的上限列表。 |

实现位置：`models/fr_f16/src/fr_f16/config.py:148`

<a id="f16controllimits-rates"></a>

#### `rates`

```python
rates: list[float]
```

返回四通道速率上限 `[N/s, rad/s, rad/s, rad/s]`。

**返回**

| 类型                     | 说明                                             |
| ------------------------ | ------------------------------------------------ |
| <code>list[float]</code> | 顺序为推力、升降舵、副翼、方向舵的速率上限列表。 |

实现位置：`models/fr_f16/src/fr_f16/config.py:162`

<a id="f16controllimits-gains"></a>

#### `gains`

```python
gains: list[float]
```

返回四通道一阶执行机构增益。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>list[float]</code> | 顺序为推力、升降舵、副翼、方向舵的增益 <code>[1.0, 20.2, 20.2, 20.2]</code>。 |

实现位置：`models/fr_f16/src/fr_f16/config.py:176`

实现位置：`models/fr_f16/src/fr_f16/config.py:90`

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
| <code>pos_ned</code> | <code>list[float]</code> | NED 位置 <code>[m]</code>。 |
| <code>vel_body</code> | <code>list[float]</code> | FRD 机体系速度 <code>[m/s]</code>。 |
| <code>euler</code> | <code>list[float]</code> | 欧拉角 <code>[rad]</code>，顺序 <code>[roll, pitch, yaw]</code>。 |
| <code>omega_body</code> | <code>list[float]</code> | FRD 机体角速度 <code>[rad/s]</code>。 |
| <code>control</code> | <code>list[float]</code> | 初始控制 <code>[thrust_N, elevator_rad, aileron_rad, rudder_rad]</code>。 |
| <code>quat</code> | <code>list[float]</code> | 由 <code>euler</code> 换算的标量在前 body-to-NED 四元数 <code>[w, x, y, z]</code>。 |

<a id="f16initialcondition-pos_ned"></a>

#### `pos_ned`

```python
pos_ned: list[float] = [0.0, 0.0, -Length.ft_to_m(10000.0)]
```

实现位置：`models/fr_f16/src/fr_f16/config.py:201`

<a id="f16initialcondition-vel_body"></a>

#### `vel_body`

```python
vel_body: list[float] = [Speed.fps_to_mps(500.0), 0.0, 0.0]
```

实现位置：`models/fr_f16/src/fr_f16/config.py:204`

<a id="f16initialcondition-euler"></a>

#### `euler`

```python
euler: list[float] = [0.0, 0.0, 0.0]
```

实现位置：`models/fr_f16/src/fr_f16/config.py:207`

<a id="f16initialcondition-omega_body"></a>

#### `omega_body`

```python
omega_body: list[float] = [0.0, 0.0, 0.0]
```

实现位置：`models/fr_f16/src/fr_f16/config.py:208`

<a id="f16initialcondition-control"></a>

#### `control`

```python
control: list[float] = [Force.lbf_to_n(1000.0), 0.0, 0.0, 0.0]
```

实现位置：`models/fr_f16/src/fr_f16/config.py:209`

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

实现位置：`models/fr_f16/src/fr_f16/config.py:214`

实现位置：`models/fr_f16/src/fr_f16/config.py:185`

<a id="f16plantconstants"></a>

### `F16PlantConstants`

```python
class F16PlantConstants(BaseModel)
```

SI 单位的标称刚体与气动参考常数。

惯量张量在 FRD 机体系下相对质心定义，非对角项保留矩阵的代数符号，而不是存储无符号的惯性积。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>mass</code> | <code>float</code> | 标称质量 <code>[kg]</code>，须为正。 |
| <code>b</code> | <code>float</code> | 翼展 <code>[m]</code>，须为正。 |
| <code>s</code> | <code>float</code> | 机翼参考面积 <code>[m^2]</code>，须为正。 |
| <code>c_bar</code> | <code>float</code> | 平均气动弦长 <code>[m]</code>，须为正。 |
| <code>x_cg_r</code> | <code>float</code> | 气动参考点纵向位置，以平均弦长归一化。 |
| <code>x_cg</code> | <code>float</code> | 实际质心纵向位置，以平均弦长归一化。 |
| <code>inertia</code> | <code>list[list[float]]</code> | 3x3 FRD 惯量张量 <code>[kg*m^2]</code>。 |
| <code>inertia_inv</code> | <code>list[list[float]]</code> | 惯量逆矩阵 <code>[1/(kg*m^2)]</code>，留空时由 <code>inertia</code> 求逆。 |

<a id="f16plantconstants-mass"></a>

#### `mass`

```python
mass: float = Mass.slug_to_kg(636.94)
```

实现位置：`models/fr_f16/src/fr_f16/config.py:48`

<a id="f16plantconstants-b"></a>

#### `b`

```python
b: float = Length.ft_to_m(30.0)
```

实现位置：`models/fr_f16/src/fr_f16/config.py:49`

<a id="f16plantconstants-s"></a>

#### `s`

```python
s: float = Length.ft_to_m(1.0) ** 2 * 300.0
```

实现位置：`models/fr_f16/src/fr_f16/config.py:50`

<a id="f16plantconstants-c_bar"></a>

#### `c_bar`

```python
c_bar: float = Length.ft_to_m(11.32)
```

实现位置：`models/fr_f16/src/fr_f16/config.py:51`

<a id="f16plantconstants-x_cg_r"></a>

#### `x_cg_r`

```python
x_cg_r: float = 0.35
```

实现位置：`models/fr_f16/src/fr_f16/config.py:52`

<a id="f16plantconstants-x_cg"></a>

#### `x_cg`

```python
x_cg: float = 0.3
```

实现位置：`models/fr_f16/src/fr_f16/config.py:53`

<a id="f16plantconstants-inertia"></a>

#### `inertia`

```python
inertia: list[list[float]] = [[Inertia.slug_ft2_to_kg_m2(9496.0), 0.0, -Inertia.slug_ft2_to_kg_m2(982.0)], [0.0, Inertia.slug_ft2_to_kg_m2(55814.0), 0.0], [-Inertia.slug_ft2_to_kg_m2(982.0), 0.0, Inertia.slug_ft2_to_kg_m2(63100.0)]]
```

实现位置：`models/fr_f16/src/fr_f16/config.py:54`

<a id="f16plantconstants-inertia_inv"></a>

#### `inertia_inv`

```python
inertia_inv: list[list[float]] = []
```

实现位置：`models/fr_f16/src/fr_f16/config.py:65`

<a id="f16plantconstants-model_post_init"></a>

#### `model_post_init`

```python
def model_post_init(__context: object) -> None
```

校验 FRD 惯量张量，并在未提供时求逆。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>&#95;&#95;context</code> | <code>object</code> | <code>—</code> | pydantic 传入的初始化上下文，本方法不使用。 |

**异常**

| 类型                    | 说明                                           |
| ----------------------- | ---------------------------------------------- |
| <code>ValueError</code> | 惯量形状不是 3x3、含非有限值、不对称或非正定。 |

实现位置：`models/fr_f16/src/fr_f16/config.py:67`

实现位置：`models/fr_f16/src/fr_f16/config.py:31`

<a id="f16sensornoiseconfig"></a>

### `F16SensorNoiseConfig`

```python
class F16SensorNoiseConfig(BaseModel)
```

固定 23 通道传感器向量的一倍标准差尺度。

模型计算 `measurement = truth + std * sample`，内部从不生成随机数。位置/速度使用 NED；欧拉角、陀螺和比力遵循 FRD 约定。控制量顺序为推力、升降舵、副翼和方向舵，混合单位 `[N, rad, rad, rad]`。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>position_std</code> | <code>list[float]</code> | NED 位置标准差 <code>[m]</code>，3 元非负。 |
| <code>velocity_std</code> | <code>list[float]</code> | NED 速度标准差 <code>[m/s]</code>，3 元非负。 |
| <code>euler_std</code> | <code>list[float]</code> | 欧拉角标准差 <code>[rad]</code>，3 元非负。 |
| <code>gyro_std</code> | <code>list[float]</code> | 陀螺标准差 <code>[rad/s]</code>，3 元非负。 |
| <code>specific_force_std</code> | <code>list[float]</code> | 比力标准差 <code>[m/s^2]</code>，3 元非负。 |
| <code>alpha_std</code> | <code>float</code> | 迎角标准差 <code>[rad]</code>，非负。 |
| <code>beta_std</code> | <code>float</code> | 侧滑角标准差 <code>[rad]</code>，非负。 |
| <code>tas_std</code> | <code>float</code> | 真空速标准差 <code>[m/s]</code>，非负。 |
| <code>qbar_std</code> | <code>float</code> | 动压标准差 <code>[Pa]</code>，非负。 |
| <code>control_std</code> | <code>list[float]</code> | 控制量标准差 <code>[N, rad, rad, rad]</code>，4 元非负。 |

<a id="f16sensornoiseconfig-position_std"></a>

#### `position_std`

```python
position_std: list[float] = [0.05, 0.05, 0.1]
```

实现位置：`models/fr_f16/src/fr_f16/config.py:291`

<a id="f16sensornoiseconfig-velocity_std"></a>

#### `velocity_std`

```python
velocity_std: list[float] = [0.02] * 3
```

实现位置：`models/fr_f16/src/fr_f16/config.py:292`

<a id="f16sensornoiseconfig-euler_std"></a>

#### `euler_std`

```python
euler_std: list[float] = [0.002] * 3
```

实现位置：`models/fr_f16/src/fr_f16/config.py:293`

<a id="f16sensornoiseconfig-gyro_std"></a>

#### `gyro_std`

```python
gyro_std: list[float] = [0.001] * 3
```

实现位置：`models/fr_f16/src/fr_f16/config.py:294`

<a id="f16sensornoiseconfig-specific_force_std"></a>

#### `specific_force_std`

```python
specific_force_std: list[float] = [0.02] * 3
```

实现位置：`models/fr_f16/src/fr_f16/config.py:295`

<a id="f16sensornoiseconfig-alpha_std"></a>

#### `alpha_std`

```python
alpha_std: float = float(np.deg2rad(0.125))
```

实现位置：`models/fr_f16/src/fr_f16/config.py:296`

<a id="f16sensornoiseconfig-beta_std"></a>

#### `beta_std`

```python
beta_std: float = float(np.deg2rad(0.125))
```

实现位置：`models/fr_f16/src/fr_f16/config.py:297`

<a id="f16sensornoiseconfig-tas_std"></a>

#### `tas_std`

```python
tas_std: float = 0.5
```

实现位置：`models/fr_f16/src/fr_f16/config.py:298`

<a id="f16sensornoiseconfig-qbar_std"></a>

#### `qbar_std`

```python
qbar_std: float = Pressure.psi_to_pa(0.00028)
```

实现位置：`models/fr_f16/src/fr_f16/config.py:299`

<a id="f16sensornoiseconfig-control_std"></a>

#### `control_std`

```python
control_std: list[float] = [0.0, *[float(np.deg2rad(0.01))] * 3]
```

实现位置：`models/fr_f16/src/fr_f16/config.py:300`

<a id="f16sensornoiseconfig-validate_vector3_std"></a>

#### `validate_vector3_std`

```python
def validate_vector3_std(value: list[float]) -> list[float]
```

校验三元传感器标准差为有限非负值。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>value</code> | <code>list[float]</code> | <code>—</code> | 待校验的 3 元标准差列表。 |

**返回**

| 类型                     | 说明                       |
| ------------------------ | -------------------------- |
| <code>list[float]</code> | 校验通过时原样返回该列表。 |

**异常**

| 类型                    | 说明                               |
| ----------------------- | ---------------------------------- |
| <code>ValueError</code> | 长度不是 3，或存在非有限值或负值。 |

实现位置：`models/fr_f16/src/fr_f16/config.py:304`

<a id="f16sensornoiseconfig-validate_control_std"></a>

#### `validate_control_std`

```python
def validate_control_std(value: list[float]) -> list[float]
```

校验四元控制标准差为有限非负值。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>value</code> | <code>list[float]</code> | <code>—</code> | 待校验的 4 元标准差列表。 |

**返回**

| 类型                     | 说明                       |
| ------------------------ | -------------------------- |
| <code>list[float]</code> | 校验通过时原样返回该列表。 |

**异常**

| 类型                    | 说明                               |
| ----------------------- | ---------------------------------- |
| <code>ValueError</code> | 长度不是 4，或存在非有限值或负值。 |

实现位置：`models/fr_f16/src/fr_f16/config.py:333`

<a id="f16sensornoiseconfig-flat_std"></a>

#### `flat_std`

```python
def flat_std() -> list[float]
```

按公开的 23 通道 `clean_y/y` 顺序返回尺度。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>list[float]</code> | 位置、速度、欧拉角、陀螺、比力、迎角、侧滑角、TAS、动压与控制的 |
| <code>list[float]</code> | 23 元拼接列表。 |

实现位置：`models/fr_f16/src/fr_f16/config.py:353`

实现位置：`models/fr_f16/src/fr_f16/config.py:271`

<a id="f16uncertaintyconfig"></a>

### `F16UncertaintyConfig`

```python
class F16UncertaintyConfig(BaseModel)
```

运行时无量纲相对扰动共用的上界。

每个不确定度 `delta` 都以 `1 + delta` 缩放标称量，编译后的模型把输入对称裁剪到 `relative_limit`。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>relative_limit</code> | <code>float</code> | 相对扰动上界，取值范围 0~0.5 且须为正。 |

<a id="f16uncertaintyconfig-relative_limit"></a>

#### `relative_limit`

```python
relative_limit: float = 0.5
```

实现位置：`models/fr_f16/src/fr_f16/config.py:268`

实现位置：`models/fr_f16/src/fr_f16/config.py:258`

<a id="f16windconfig"></a>

### `F16WindConfig`

```python
class F16WindConfig(BaseModel)
```

稳态风、风切变与 Dryden 默认值。

`wind_direction` 是从 NED 正北顺时针量取的弧度。运行时参数可以在不重新编译的情况下调整风速、风向和湍流强度。Dryden 成形滤波器使用植物常数中配置的翼展，并在此保留低/高空标定参数。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>runway_altitude</code> | <code>float</code> | NED 参考跑道高度 <code>[m]</code>。 |
| <code>wind_speed</code> | <code>float</code> | 参考稳态风速 <code>[m/s]</code>，非负。 |
| <code>wind_direction</code> | <code>float</code> | 平均风向 <code>[rad]</code>，从正北顺时针。 |
| <code>turbulence_level</code> | <code>float</code> | Dryden 湍流强度，取值范围 0~7。 |
| <code>wind_speed_low</code> | <code>float</code> | Dryden 低空风速输入 <code>[m/s]</code>，须为正。 |
| <code>scale_length_high</code> | <code>float</code> | Dryden 高空尺度长度 <code>[m]</code>，须为正。 |

<a id="f16windconfig-runway_altitude"></a>

#### `runway_altitude`

```python
runway_altitude: float = 0.0
```

实现位置：`models/fr_f16/src/fr_f16/config.py:248`

<a id="f16windconfig-wind_speed"></a>

#### `wind_speed`

```python
wind_speed: float = 0.0
```

实现位置：`models/fr_f16/src/fr_f16/config.py:249`

<a id="f16windconfig-wind_direction"></a>

#### `wind_direction`

```python
wind_direction: float = 0.0
```

实现位置：`models/fr_f16/src/fr_f16/config.py:250`

<a id="f16windconfig-turbulence_level"></a>

#### `turbulence_level`

```python
turbulence_level: float = 0.0
```

实现位置：`models/fr_f16/src/fr_f16/config.py:251`

<a id="f16windconfig-wind_speed_low"></a>

#### `wind_speed_low`

```python
wind_speed_low: float = 15.0
```

实现位置：`models/fr_f16/src/fr_f16/config.py:252`

<a id="f16windconfig-scale_length_high"></a>

#### `scale_length_high`

```python
scale_length_high: float = 533.4
```

实现位置：`models/fr_f16/src/fr_f16/config.py:255`

实现位置：`models/fr_f16/src/fr_f16/config.py:232`
