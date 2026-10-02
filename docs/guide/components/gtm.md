# gtm：运输机模型

`fr_gtm` 把 NASA Generic Transport Model 的公开气动、推进与质量数据建成一个可编译、可仿真、可配平线性化的运输机模型：25 维状态覆盖刚体运动、四个作动器位置与 Dryden 大气紊流滤波器，21 通道观测给出气流角、过载、姿态与速度。它同时提供全尺寸与缩比两套模型、四种襟翼与起落架构型，以及一个可选的起落架地面接触系统。这页说明它的用途、安装、使用范式、示例与常见问题。

## 用途

| 你想要的能力 | 入口 |
| --- | --- |
| 构建运输机模型 | `GTMSystem` 组装系统，`GTMConfig.default` 生成与尺度、构型一致的配置，`GTMConfig.from_toml` 从稀疏 TOML 覆盖字段 |
| 选择尺度与构型 | `GTMConfig.default(is_fullscale, mode)`，`Mode` 的 `normal`、`0.5_flap_gear_up`、`1_flap_gear_up`、`1_flap_gear_down` 四个取值 |
| 取初值 | `build_initial_state` 给出平飞默认状态，`build_ground_initial_state` 给出跑道坐标系下的滑行与接地状态 |
| 直接构造状态 | 用完整路径 `model.x.build({...})` 给出 `Root.eom::` 的位置、速度、四元数与角速度，以及 `Root.actuator::position` |
| 给出扰动参数 | `model.p.build({...})` 覆盖 `Root.wind.params::` 的 `wind_speed`、`wind_direction`、`turbulence_level`，以及 `Root.mass::`、`Root.aero::` 的不确定度 |
| 仿真与记录 | 调用 `model.discrete_fn` 逐步推进，用 `Recorder` 落盘，`just example-simulate` 是完整示例 |
| 配平与线性化 | `TrimSolver` 与 `LinearizationSolver` 接受 `TrimSpec`、`LinearizationSpec`，要求 CasADi 后端 |
| 跨后端对比 | 同一初值下对比 NumPy、CasADi、native 与 JAX 的一次求值，`just example-backends` 是完整示例 |
| 起落架地面接触 | `GTMConfig.default(enable_ground=True)` 打开 `GroundContact` 系统，输出法向力、穿透量与摩擦力分量 |
| 接入飞行手柄 | `examples/fly_stick_gtm.py` 用 fly_stick 驱动模型并推送状态到 fly_ruler_proto，`examples/fly_active_sidestick_gtm.py` 接入主动侧杆 |
| 接入 Proto 遥测 | `airdata_angles_to_proto_radians` 把攻角与侧滑角从度换算成弧度 |

## 安装

模型包是 uv workspace 成员，在仓库根目录执行：

```bash
just setup
```

安装完成后即可导入并构建默认模型：

```python
import fr_gtm

cfg = fr_gtm.GTMConfig.default()
```

可选的 JAX 后端通过 extra 安装：

```bash
cd models/fr_gtm && uv sync --extra jax
```

飞行手柄与 Proto 依赖是可选件，在模型目录里执行 `cd models/fr_gtm && just setup-stick` 校验可导入性。

## 使用范式

### 构建模型

配置与系统分开构造。`GTMConfig.default` 负责把所有嵌套配置按同一尺度与构型推导出来，尺度与构型是编译期配置，切换它们要重新调用 `default`：

```python
import fly_ruler_core as fr
import fr_gtm

cfg = fr_gtm.GTMConfig.default(is_fullscale=True, mode=fr_gtm.Mode.NORMAL)
builder = fr_gtm.GTMSystem(cfg, name="Root")
```

`GTMSystem` 只做语义接线：作动器、风、质量、气动、发动机、刚体与传感器各自成块，气动表的方向与单位转换留在块内部，输入输出用完整路径标识。

### 编译

编译走 core 的流程，后端可以选择 NumPy、CasADi 或 JAX，积分器用 `euler` 或 `rk4`：

```python
model = fr.Compiler(
    fr.CompilerSpec(backend=fr.backends.numpy, integrator="rk4", dt=0.01)
).compile(builder)

assert model.artifact is not None
```

JAX 后端需要先配置运行策略，CPU 与 float64 的写法见 `models/fr_gtm/examples/backend_compare.py`：

```python
import fly_ruler_core as fr

fr.configure_jax_runtime(
    fr.JaxRuntimePolicy(platforms=("cpu",), preallocate=False, enable_x64=True)
)
```

### 给出初值与参数

默认初值由 `build_initial_state` 生成：机体轴向前 50 m/s，姿态与角速度为零，位置在 NED 原点。需要精确指定时用完整路径覆盖：

```python
import numpy as np

x = model.x.build(
    {
        "Root.eom::pos_ned": [0.0, 0.0, -1000.0],
        "Root.eom::vel_body": [100.0, 0.0, 0.0],
        "Root.eom::quat": [1.0, 0.0, 0.0, 0.0],
        "Root.actuator::position": [0.0, 0.0, 0.0, 40.0],
    }
)
```

高度是 `-pos_ned[2]`，也就是向下的 NED 位置分量取负。系统输入同样用完整路径构造：

```python
u = model.u.build(
    {
        "Root::u": [0.0, 0.0, 0.0, 40.0],  # 升降舵/副翼/方向舵（度）与油门（百分比）
        "Root::d": np.zeros(4),  # Dryden 滤波器的四个噪声输入
        "Root::n": np.zeros(21),  # 21 通道传感器噪声
    }
)
```

所有随机量都是外部输入，全零输入下模型是确定性的。运行时参数用 `model.p.build` 覆盖，风参数的公开单位是弧度与 m/s，不确定度按分量给出：

```python
p = model.p.build(
    {
        "Root.wind.params::wind_speed": [12.0],
        "Root.wind.params::wind_direction": [np.deg2rad(35.0)],
        "Root.wind.params::turbulence_level": [3.0],
        "Root.mass::weight_unc": [0.03],
        "Root.aero::c_static_unc": np.linspace(-0.03, 0.03, 6),
    }
)
```

`models/fr_gtm/examples/disturbances.py` 把稳态风、Dryden 紊流、参数不确定度与传感器噪声放在一段里演示。

### 仿真与记录

编译后的模型通过 `model.discrete_fn(t, x, xd, u, p)` 逐步推进，结果用 `Recorder` 记录：

```python
from pathlib import Path

from fly_ruler_std.runtime.record import Recorder

xd = model.xd.build()
recorder = Recorder(model, Path("results") / "gtm_nominal")
for step in range(100):
    x, xd, y, effects = model.discrete_fn(step * 0.01, x, xd, u, p)
    recorder.record(
        step, (step + 1) * 0.01, x=x, xd=xd, y=y, u=u, p=p, effect=effects
    )
recorder.save("nominal")
```

`model.y.read(y, by="path")` 按完整路径取回单个输出，例如 `Root::altitude` 与 `Root::V`。记录格式与回读流程见[记录与回读](../runtime/recording.md)。

### 配平与线性化

两个求解器都要求 CasADi 后端，工作点、约束与参数覆盖用完整路径给出，路径写错直接抛 `KeyError`：

```python
from fly_ruler_std.runtime.linearize import (
    LinearizationSolver, LinearizationSpec
)

linear = LinearizationSolver(
    model,
    LinearizationSpec(
        x_op=x_op,
        u_op=u_op,
        x_keys=["Root.eom::vel_body", "Root.eom::omega_body", "Root.actuator::position"],
        u_keys=["Root::u"],
        y_keys=["Root::clean_y"],
    ),
).solve()
```

`just example-trim` 给出完整的 `TrimSpec` 与 `LinearizationSpec`，包括被配平状态、约束的导数路径与初始猜测。

### 接入飞行手柄

`models/fr_gtm/examples/fly_stick_gtm.py` 用 fly_stick 读取手柄，默认设备配置文件是 `models/fr_gtm/examples/fly_stick_profiles/t16000m.toml`，默认运行后端是 native：先用 CasADi 编译，再经 `fly_ruler_core.codegen` 生成可缓存的 C++/pybind11 扩展。没有硬件时用 dry-run：

```bash
cd models/fr_gtm && just example-fly-stick --dry-run --no-stick --no-proto
```

接真实设备并推送 Proto 遥测：

```bash
cd models/fr_gtm && just example-fly-stick --profile examples/fly_stick_profiles/t16000m.toml
```

脚本同时提供 `--backend numpy`、`--integrator euler`、`--hz`、`--record-hz`、`--control-scale`、`--axis-deadband`、`--initial-altitude`、`--initial-speed`、`--nominal-throttle` 与四个 `--invert-*` 开关。主动侧杆用另一个入口，它把 T16000M 的偏航与油门和主动侧杆的滚转、俯仰合并，失效或超过 `--active-stale-after-ms` 时滚转与俯仰归零：

```bash
cd models/fr_gtm && just example-active-sidestick --dry-run
```

## 示例

`models/fr_gtm/examples/` 下的脚本分三类。

离线仿真与检查：

- `models/fr_gtm/examples/inspect_model.py`：编译默认模型并打印产物路径、缓存命中与状态、输入、输出的完整路径清单，对应 `just example-inspect`
- `models/fr_gtm/examples/simulate.py`：从 1000 m 与 100 m/s 起做 100 步仿真，用 `Recorder` 写入 `results/gtm_nominal/`，对应 `just example-simulate`
- `models/fr_gtm/examples/disturbances.py`：演示稳态风、Dryden 紊流、参数不确定度与传感器噪声，对应 `just example-disturbances`
- `models/fr_gtm/examples/ground_operations.py`：`takeoff` 与 `touchdown` 两个场景的起落架地面接触仿真，支持 `numpy`、`casadi`、`jax`、`native` 四种后端，对应 `just example-ground <scenario>`
- `models/fr_gtm/examples/backend_compare.py`：在 NumPy、CasADi 与可选的 JAX 上对比同一次求值，对应 `just example-backends`
- `models/fr_gtm/examples/trim_linearize.py`：用 CasADi 后端配平并线性化，打印 `A`、`B`、`C`、`D` 形状，对应 `just example-trim`
- `models/fr_gtm/examples/benchmark_jax_compile.py`：度量 JAX 的跟踪、lower 与编译耗时，结果写入 `build/jax_compile_benchmark.json`，对应 `just benchmark-jax-compile`

手柄联调：

- `models/fr_gtm/examples/fly_stick_gtm.py`：连接 T16000M 与 Proto 服务器，默认地址 `127.0.0.1:18002`，对应 `just example-fly-stick`
- `models/fr_gtm/examples/fly_active_sidestick_gtm.py`：接入主动侧杆，默认 Teensy 主机为 `30.30.30.6`，对应 `just example-active-sidestick`
- `models/fr_gtm/examples/fly_stick_profiles/t16000m.toml`：Thrustmaster T.16000M 的设备映射，供两个手柄脚本通过 `--profile` 加载

这些离线脚本由 `just test-examples` 串联执行，手柄脚本的 dry-run 由 `just test-examples-stick` 执行。

## 排障

| 现象 | 先查什么 |
| --- | --- |
| 姿态或高度与预期相反 | 约定是 NED/FRD 与 scalar-first 四元数，高度取 `-pos_ned[2]` |
| 找不到变量路径 | 用 `model.x.keys`、`model.u.keys`、`model.y.keys` 打印实际路径，例子里 `Root.eom::`、`Root.actuator::`、`Root::u` 都是完整路径 |
| 风的方向不对 | 公开的 `wind_direction` 单位是弧度，从 NED 北向顺时针度量；冻结参考轨迹里存的是度 |
| 后端之间数值有差异 | 先用同一初值与 `dt` 对比，再确认 JAX 是否开了 x64，CPU 策略见 `backend_compare.py` |
| 配平不收敛 | 检查被配平状态、约束的导数路径与初始猜测，四个作动器位置与六个 Dryden 状态需要一起约束 |
| native 后端第一次运行很慢 | 首次会编译并缓存 C++ 扩展，后续运行复用缓存 |
| 手柄输入无响应 | 确认 `--profile` 指向的设备文件与硬件匹配，以及 `--no-stick` 是否被打开 |

## 相关页面

- [gtm 实现](../../dev/components/gtm.md)：建模、参数与验证
- [记录与回读](../runtime/recording.md)：`Recorder` 与 `Loader` 的使用方式
- [fly_stick 组件](fly_stick.md)：设备描述文件与手柄输入
- [API 参考](../../api/gtm/index.md)：`fr_gtm` 的完整签名
