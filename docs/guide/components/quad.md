# quad：四旋翼模型

`fr_quad` 把一架小型四旋翼整理成可以直接编译执行的模型包：刚体方程用 std 的六自由度块，推进由实测的电机与螺旋桨标定表驱动，X 型布局给出滚转、俯仰与偏航力矩，另有 NED 风、四点多点地面接触、运行时不确定度参数和 19 通道传感器向量。它负责「从归一化电机指令到完整状态轨迹」这一段：给指令与风，得到位置、速度、姿态、转速与接触力。读完这页你能装好模型包、从 TOML 取参数、构造初值、推进任意时长，并把结果记录后按完整路径读回。要改动气动、推进或布局，见 [quad 实现](../../dev/components/quad.md)。

## 用途

| 你想要的能力 | 入口 |
| --- | --- |
| 组装整机系统 | `QuadSystem` |
| 从 TOML 读参数 | `load_config` |
| 取源码默认参数并做校验 | `QuadRotorConfig` |
| 构造水平静止初值 | `build_initial_state` |
| 给质量与惯量加运行时不确定度 | `MassProperties`、`UncertaintyConfig` |
| 把归一化指令变成转速 | `QuadRotorMotor` |
| 算推力、力矩与气动阻力 | `QuadRotorAerodynamics` |
| 给 NED 风 | `ExternalWind` |
| 打开四点多点地面接触 | `GroundContact`、`GroundContactConfig`、`GroundContactPointConfig` |
| 取 19 通道传感器向量 | `QuadSensor`、`SensorNoiseConfig` |

刚体方程、重力与地面接触的实现来自 std，模型包提供布局、标定表与默认配置；飞行控制、导航与状态估计不在模型包内。

## 安装

模型包是仓库 uv workspace 的成员，依赖发行名 `fly-ruler`。在仓库根目录执行：

```bash
just setup
```

只处理模型包时也可以在自己的目录里同步环境：

```bash
cd models/fr_quad
just setup
```

导入名与发行名不同：

```python
import fr_quad
```

需要 JAX 后端时，在模型目录安装 `models/fr_quad/pyproject.toml` 里声明的 `jax` 可选依赖，GPU 对应 `jax-cuda12`、`jax-cuda13`。

## 使用范式

### 构建模型

`QuadSystem` 是 `@fr.system` 声明，调用时给配置与根系统名，得到的构建器交给 `Compiler`：

```python
from pathlib import Path

import fly_ruler_core as fr

from fr_quad import QuadSystem, load_config

cfg = load_config(Path("models/fr_quad/config.toml"))
model = fr.Compiler(
    fr.CompilerSpec(backend=fr.backends.numpy, integrator="rk4", dt=0.01)
).compile(QuadSystem(cfg, name="Root"))
```

`QuadSystem` 实例化 `mass`、`rb`、`rotor`、`aero`、`gravity`、`wind`、`ground`、`sensor` 八个块并完成连接；根系统名为 `Root`，编译后的完整路径都以它开头。换后端只改 `CompilerSpec.backend`，JAX 需要先调 `fr.configure_jax_runtime(...)` 打开 x64。

### 给出配置与参数

`load_config` 读取 `models/fr_quad/config.toml` 的 `uav_model` 与 `fm_model` 两节，地面、不确定度与传感器噪声可选；直接 `QuadRotorConfig()` 则取源码里的默认值。两节的关键字段是质量、惯量与标定表：

```toml
[uav_model]
mass = 1.612868879
inertia = [
  0.00937366, -0.00011772,  0.00007083,
  -0.00011772,  0.01175506, -0.00011032,
  0.00007083, -0.00011032,  0.01753355,
]

[fm_model]
pwm_to_rpm_breakpoints = [1301.0, 1347.0, 1402.0, 1459.0, 1522.0, 1591.0, 1661.0, 1702.0, 1778.0, 1932.0]
pwm_to_rpm_table = [2847.0, 3689.0, 4585.0, 5400.0, 6400.0, 7000.0, 7800.0, 8222.0, 9300.0, 10700.0]
rpm_to_thrust_breakpoints = [2847.0, 3689.0, 4585.0, 5400.0, 6400.0, 7000.0, 7800.0, 8222.0, 9300.0, 10700.0]
rpm_to_thrust_table = [0.6664, 1.4308, 2.3422, 3.3418, 4.9098, 5.929, 7.399, 7.6244, 10.976, 13.72]
motor_time_constant = 0.02
initial_rpm = 5271.2117152035735
arm_length = 0.205
motor_directions = [1.0, 1.0, -1.0, -1.0]
```

`QuadRotorConfig` 在构造时校验惯量的形状、对称性与正定性，并求逆得到 `inertia_inv`；惯量既可以写成扁平的 9 个数，也可以写成嵌套的 3×3。

### 给出初值与输入

```python
import numpy as np

from fr_quad import build_initial_state

x0 = build_initial_state(model, cfg, altitude_agl_m=1.0)
xd0 = model.xd.build()
u0 = model.u.build(
    {
        "Root::motor_cmds": np.zeros(4),
        "Root::wind_ned": np.zeros(3),
        "Root::sensor_noise": np.zeros(19),
    }
)
p0 = model.p.default()
```

`build_initial_state` 给出水平静止初值，`altitude_agl_m` 是最低接触点到地面的间隙：取零时接触点落在静态弹簧预压位置，重心会随压缩略微下移。`motor_rpm` 不给就用配置里的标称近似悬停转速 `initial_rpm`，落震与自由落体场景传 `0.0`。

三个根输入分别是归一化电机指令、NED 风与标准化噪声。`motor_cmds` 是长度 4 的 `[-1, 1]` 指令，`-1` 与 `+1` 仿射映射到 PWM 1000 与 2000，再裁剪到 `[0, 2400]`；`sensor_noise` 是 19 个标准化样本，逐通道乘标准差后加到真值上，模型本身不产生随机数。参数用 `model.p.default()` 取声明默认值，也可以 `model.p.build({...})` 覆盖 `Root.mass::mass_unc`、`Root.aero::drag_unc` 这类路径，改这些参数不用重新编译。

### 推进

`discrete_fn(t, x, xd, u, p)` 返回新的连续状态、新的离散状态、本步输出与 effects，不修改传入的数组：

```python
dt = 0.01
x, xd = x0, xd0
for step in range(300):
    x, xd, y, effects = model.discrete_fn(step * dt, x, xd, u0, p0)

output = model.y.read(y, by="path")
print(output["Root::pos_ned"], output["Root::vel_ned"])
```

数组的内部排列由编译结果决定，按完整路径读写就不必关心下标；跨后端时先用 `backend.runtime.to_numpy(...)` 把结果转成 NumPy，再交给 `model.y.read(..., by="path")`。

### 记录与回读

`Recorder` 按编译后的布局解释数组，落盘成 Parquet 与一份 JSON 说明；`Loader` 需要同一个模型，才能把列名还原成完整路径：

```python
from fly_ruler_std.runtime.record import Loader, Recorder

recorder = Recorder(model, Path("results/quad_nominal"))
for step in range(300):
    x, xd, y, effects = model.discrete_fn(step * dt, x, xd, u0, p0)
    recorder.record(step, (step + 1) * dt, x=x, xd=xd, y=y, u=u0, p=p0, effect=effects)

recorder.save("simulation")

loader = Loader("results/quad_nominal", filename="simulation", model=model)
pos_ned = loader.get_y("Root::pos_ned")
```

记录哪些量、`record` 的每个参数与文件结构见[记录与回读](../runtime/recording.md)。

## 示例

`models/fr_quad/examples/` 下有六个脚本，各自配一条 recipe，命令在 `models/fr_quad/` 目录下执行：

- `models/fr_quad/examples/free_fall.py`：把 `initial_rpm` 改成 0 后从 10 m 无动力下落 5 s，并打印轨迹，演示自由落体、触地与稳定；`just example-free-fall`
- `models/fr_quad/examples/simulate.py`：从 1 m 高度推进 300 步并用 `Recorder` 保存，演示初值构造、参数默认值与记录流程；`just example-simulate`
- `models/fr_quad/examples/trim_linearize.py`：先从推力表反查悬停转速与指令，再用 `TrimSolver` 求部分悬停配平，最后用 `LinearizationSolver` 给出 A、B、C、D，演示配平与线性化；`just example-trim`
- `models/fr_quad/examples/backend_compare.py`：逐个编译 NumPy、CasADi，环境里装了 JAX 就再加上 JAX，对比编译耗时与状态导数、输出的最大偏差；`just example-backends`
- `models/fr_quad/examples/disturbances.py`：对悬停、滚转、俯仰、总距与北风五个场景各算一步，打印最大状态导数与旋翼转速均值；`just example-disturbances`
- `models/fr_quad/examples/inspect_model.py`：打印 artifact 路径与缓存命中情况、各变量向量的长度，以及状态、输入、输出的完整路径清单；`just example-inspect`

六个脚本串行运行用 `just test-examples`。完整的记录与回读流程见[首个完整任务](../quickstart.md)。

## 排障

| 现象 | 先查什么 |
| --- | --- |
| 姿态或推力方向与预期相反 | 约定是世界 NED、机体 FRD、机体 z 向下、推力沿机体 -z，四元数为 scalar-first 的 `[w, x, y, z]` |
| 旋翼力矩方向不对 | 旋翼顺序固定为右前、左后、左前、右后，`motor_directions` 给出反扭矩符号 |
| 静止时下沉或穿地 | `altitude_agl_m` 是接触点到地面的间隙；接触开启且间隙为零时，重心位于静态弹簧预压后下移的位置 |
| 电机指令没有响应 | 指令是长度 4 的 `[-1, 1]` 数组，先仿射到 PWM 1000 到 2000 再裁剪，确认给的是 `Root::motor_cmds` |
| 后端之间数值不同 | 用同一初值、输入与 `dt` 对比；JAX 路径需要 x64，CasADi 的写保护策略也会影响产物复用 |
| 悬停配平不收敛 | 从 `rpm_to_thrust_table` 反查初始转速，确认 `Root.rotor::motor_rpms` 的导数约束与初值在同一量级 |
| 记录读不回 | `Loader` 必须拿到编译同一个模型的实例，否则列名无法还原成完整路径 |

## 相关页面

- [std 组件](std.md)：复用的标准块、工程函数与记录回读
- [首个完整任务](../quickstart.md)：声明、编译、推进与记录的最小流程
- [记录与回读](../runtime/recording.md)：`Recorder` 与 `Loader` 的参数与文件结构
- [quad 实现](../../dev/components/quad.md)：块组织、公开接口、扩展点与验证
- [API 参考](../../api/quad/index.md)：`fr_quad` 的完整签名与示例
