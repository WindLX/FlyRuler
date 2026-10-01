# fr_f16.system

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

NED 导航、FRD 机体系下的顶层 SI F-16 植物装配。

标量在前的四元数表示机体相对 NED 的姿态。HIFI 气动消耗空气相对速度与角速度；风成形和刚体方程由 std 负责，而 F-16 专有表、执行机构、质量不确定度、推力和文档化的传感器向量由本包各块负责。

## 公开成员

| 名称 | 类型 | 定义位置 |
| --- | --- | --- |
| [`initial_lef`](#initial_lef) | 函数 | 本页 |
| [`F16System`](#f16system) | 函数 | 本页 |
| [`build_initial_state`](#build_initial_state) | 函数 | 本页 |
| [`build_input`](#build_input) | 函数 | 本页 |
| [`build_ground_initial_state`](#build_ground_initial_state) | 函数 | 本页 |

## 定义

<a id="initial_lef"></a>

### `initial_lef`

```python
def initial_lef(altitude_m: float, tas_mps: float, alpha_rad: float, atmosphere: F16AtmosphereModel = 'pyf16') -> float
```

计算配平状态下的前缘襟翼角。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>altitude_m</code> | <code>float</code> | <code>—</code> | 海拔高度 <code>[m]</code>。 |
| <code>tas_mps</code> | <code>float</code> | <code>—</code> | 真空速 <code>[m/s]</code>。 |
| <code>alpha_rad</code> | <code>float</code> | <code>—</code> | 迎角 <code>[rad]</code>。 |
| <code>atmosphere</code> | <code>F16AtmosphereModel</code> | <code>'pyf16'</code> | 空气数据模型，<code>"pyf16"</code> 或 <code>"atmos76"</code>。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>float</code> | 前缘襟翼角 <code>[rad]</code>，裁剪到 0~25 deg 等效范围。 |

**异常**

| 类型                    | 说明                                       |
| ----------------------- | ------------------------------------------ |
| <code>ValueError</code> | <code>atmosphere</code> 不是支持的模型名。 |

实现位置：`models/fr_f16/src/fr_f16/system.py:85`

<a id="f16system"></a>

### `F16System`

```python
def F16System(cfg: F16Config = _DEFAULT_CONFIG) -> None
```

组装完整的 F-16 植物、扰动与观测。

`u` 为 `[thrust_N, elevator_rad, aileron_rad, rudder_rad]`，`d` 为四通道 Dryden 白噪声激励，`n` 为固定 23 通道 `clean_y/y` 传感器布局的标准化噪声。地面接触只在 `cfg.ground.enabled` 为真时接入。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>F16Config</code> | <code>_DEFAULT_CONFIG</code> | 完整 F-16 配置，默认使用模块级 <code>_DEFAULT_CONFIG</code>。 |

```python
import fly_ruler_core as fr
from fr_f16 import F16Config, F16System

cfg = F16Config.default()
builder = F16System(cfg, name="Root")
model = fr.Compiler(
    fr.CompilerSpec(backend=fr.backends.numpy, integrator="rk4", dt=0.01)
).compile(builder)
```

实现位置：`models/fr_f16/src/fr_f16/system.py:117`

<a id="build_initial_state"></a>

### `build_initial_state`

```python
def build_initial_state(model: fr.CompiledModel[Any], cfg: F16Config = _DEFAULT_CONFIG) -> np.ndarray
```

用完整变量路径构建 27 元标称初始状态。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>fr.CompiledModel[Any]</code> | <code>—</code> | 已编译的 F-16 模型。 |
| <code>cfg</code> | <code>F16Config</code> | <code>_DEFAULT_CONFIG</code> | 提供初始位置、速度、四元数、角速度和舵面的配置。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>np.ndarray</code> | 27 元 <code>float64</code> 状态向量，含 <code>Root.lef::lef</code>、 |
| <code>np.ndarray</code> | <code>Root.lef::feedback_state</code> 和 |
| <code>np.ndarray</code> | <code>Root.wind.dryden::u_gw/v_gw/w_gw/p_gw/q_gw/r_gw</code> 六个 Dryden 内部状态。 |

```python
import fly_ruler_core as fr
from fr_f16 import F16Config, F16System, build_initial_state

cfg = F16Config.default()
model = fr.Compiler(
    fr.CompilerSpec(backend=fr.backends.numpy, integrator="rk4", dt=0.01)
).compile(F16System(cfg, name="Root"))
x0 = build_initial_state(model, cfg)
```

实现位置：`models/fr_f16/src/fr_f16/system.py:290`

<a id="build_input"></a>

### `build_input`

```python
def build_input(model: fr.CompiledModel[Any], command: list[float] | np.ndarray | None = None, *, dryden_noise: list[float] | np.ndarray | None = None, sensor_noise: list[float] | np.ndarray | None = None) -> np.ndarray
```

构建完整的 `u/d/n` 向量，缺省为确定性零值。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>fr.CompiledModel[Any]</code> | <code>—</code> | 已编译的 F-16 模型。 |
| <code>command</code> | <code>list[float] \| np.ndarray \| None</code> | <code>None</code> | 4 元控制 <code>[thrust_N, elevator_rad, aileron_rad, rudder_rad]</code>； 为 <code>None</code> 时使用默认初始舵面。 |
| <code>dryden_noise</code> | <code>list[float] \| np.ndarray \| None</code> | <code>None</code> | 4 元 Dryden 白噪声输入；为 <code>None</code> 时取零。 |
| <code>sensor_noise</code> | <code>list[float] \| np.ndarray \| None</code> | <code>None</code> | 23 元标准化传感器噪声；为 <code>None</code> 时取零。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>np.ndarray</code> | 按 <code>model.u</code> 布局拼接的 <code>u/d/n</code> 向量。 |

```python
import fly_ruler_core as fr
from fr_f16 import F16Config, F16System, build_input

cfg = F16Config.default()
model = fr.Compiler(
    fr.CompilerSpec(backend=fr.backends.numpy, integrator="rk4", dt=0.01)
).compile(F16System(cfg, name="Root"))
u0 = build_input(model, cfg.initial.control)
```

实现位置：`models/fr_f16/src/fr_f16/system.py:348`

<a id="build_ground_initial_state"></a>

### `build_ground_initial_state`

```python
def build_ground_initial_state(model: fr.CompiledModel[Any], cfg: F16Config, *, forward_speed_mps: float = 0.0, altitude_agl_m: float = 0.0, sink_rate_mps: float = 0.0) -> np.ndarray
```

构建用于地面滑跑或接地的跑道相对状态。

`forward_speed_mps` 是沿 NED 正北的水平速度，`sink_rate_mps` 是正的 NED 下降速度。两者在写入刚体状态前旋转到 FRD，因此带俯仰的接地姿态不会产生非预期的爬升或下沉。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>fr.CompiledModel[Any]</code> | <code>—</code> | 已编译的 F-16 模型。 |
| <code>cfg</code> | <code>F16Config</code> | <code>—</code> | F-16 配置，提供植物常数与地面接触几何。 |
| <code>forward_speed_mps</code> | <code>float</code> | <code>0.0</code> | 沿 NED 正北的水平速度 <code>[m/s]</code>，须有限且非负。 |
| <code>altitude_agl_m</code> | <code>float</code> | <code>0.0</code> | 离地高度 <code>[m]</code>，须有限且非负。 |
| <code>sink_rate_mps</code> | <code>float</code> | <code>0.0</code> | NED 下降速度 <code>[m/s]</code>，须有限且非负。 |

**返回**

| 类型                    | 说明                                  |
| ----------------------- | ------------------------------------- |
| <code>np.ndarray</code> | 27 元 <code>float64</code> 状态向量。 |

**异常**

| 类型                    | 说明                       |
| ----------------------- | -------------------------- |
| <code>ValueError</code> | 任一标量输入非有限或为负。 |

```python
import fly_ruler_core as fr
from fr_f16 import F16Config, F16System, build_ground_initial_state

cfg = F16Config.default(enable_ground=True)
model = fr.Compiler(
    fr.CompilerSpec(backend=fr.backends.numpy, integrator="rk4", dt=0.01)
).compile(F16System(cfg, name="Root"))
x0 = build_ground_initial_state(model, cfg, forward_speed_mps=50.0)
```

实现位置：`models/fr_f16/src/fr_f16/system.py:398`
