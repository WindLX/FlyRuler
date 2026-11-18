# 推进与记录

编译后的模型提供两个求值函数：`discrete_fn` 推进一步，`continuous_fn` 只求当前点的导数。这一章给出两者的调用约定、输出分组与落盘回读方式。

## 最小可运行

```python
y = None
for step in range(100):
    x, xd, y, effects = model.discrete_fn(step * 0.01, x, xd, u, p)
```

`discrete_fn(t, x, xd, u, p)` 返回新的连续状态、离散状态、本步输出与 effects，不修改传入的数组，因此每步都可以自行决定是否保留历史。完整脚本见 `models/fr_f16/examples/simulate.py`。

只关心导数或做一次快速评估时用 `continuous_fn`：

```python
xdot, _, y, _ = model.continuous_fn(0.0, x, model.xd.build(), u, model.p.default())
```

F-16 模型没有离散状态（`model.n_xd` 为 0），`model.xd.build()` 给的是空向量，但签名要求照传。

## 输出分组

根反馈共 4 条路径、53 个数值，地面开关不改变 y 布局：

| 路径                   | 内容                                         |
| ---------------------- | -------------------------------------------- |
| `Root::clean_y`        | 23 路无噪声物理观测                          |
| `Root::y`              | 23 路带噪测量                                |
| `Root::moment_aero`    | 3 路气动力矩，供系统级控制效能 Jacobian 查询 |
| `Root::control_actual` | 4 路实际作动器状态，作为同一查询的自变量     |

23 路观测顺序是 NED 位置 `0:3`、NED 速度 `3:6`、欧拉角 `6:9`、角速度 `9:12`、比力 `12:15`、迎角 `15`、侧滑角 `16`、TAS `17`、动压 `18` 和实际作动器状态 `19:23`。`Y_INDEX` 给出语义下标，`read_observation` 在显式主机边界读取不可变观测：

```python
from fr_f16 import F16Paths, read_observation

observation = read_observation(model, y, clean=True)
print(observation.tas, observation.qbar)
paths = F16Paths()
state = model.x.read(x, by="path")
diagnostics = model.effects.read(effects, by="path")
print(state[paths.x.quat])
print(diagnostics[paths.effects.mach])
```

四元数、机体速度、LEF 与 Dryden 内部状态从 x 读取。气动载荷和大气量由 `Root.aero::*` 拥有，质量由 `Root.mass::*`、推力由 `Root.propulsion::force_body`、风由 `Root.wind::*` 拥有。合力与重力、七条 `Root::ground_*` 接触诊断属于装配层 effects；地面诊断仅在开启接触时存在。

## 记录与回读

```python
from pathlib import Path

from fly_ruler_std.runtime.record import Loader, Recorder

output_dir = Path("results") / "f16_nominal"
recorder = Recorder(model, output_dir)
for step in range(100):
    x, xd, y, effects = model.discrete_fn(step * 0.01, x, xd, u, p)
    recorder.record(
        step,
        (step + 1) * 0.01,
        x=x,
        xd=xd,
        y=y,
        u=u,
        p=p,
        effect=effects,
    )
recorder.save("nominal")

loader = Loader(output_dir, filename="nominal", model=model)
pos_ned = loader.get_x("Root.eom::pos_ned")
```

`Recorder` 按编译后的布局解释数组并落盘成 Parquet 与元数据，列名是「类别:完整路径[分量]」；`Loader` 与 `model.y.read` 都按完整路径取值。批量回读与时间区间筛选见[记录与回读](/guide/runtime/recording)。

## 示例脚本

命令在 `models/fr_f16/` 下执行：

| 脚本 | 内容 | 命令 |
| --- | --- | --- |
| `models/fr_f16/examples/inspect_components/airdata.py` | 打印布局、保存 ModelProgram 并打开 Graph | `just example-inspect` |
| `models/fr_f16/examples/simulate.py` | 100 步标称仿真，记录后回读姿态、气动力矩与马赫数、动压 | `just example-simulate` |
| `models/fr_f16/examples/disturbances.py` | 同一初值下比较标称、稳态风、Dryden、传感器噪声与不确定度 | `just example-disturbances` |
| `models/fr_f16/examples/trim_linearize.py` | CasADi 上配平并求 A、B、C、D | `just example-trim` |
| `models/fr_f16/examples/backend_compare.py` | NumPy、CasADi 与可选 JAX 的数值偏差 | `just example-backends` |
| `models/fr_f16/examples/ground_operations.py` | 起飞滑跑或接地，支持四个后端 | `just example-ground --scenario takeoff` |
| `models/fr_f16/examples/fly_stick_f16.py` | 手柄实时驾驶并推送 Proto 状态 | `just example-fly-stick` |

`just test-examples` 串行运行六个离线示例，inspect 使用 `--no-graph`；手柄入口另用 `just test-examples-stick` 做无设备检查。

## 边界与常见坑

| 情况 | 说明 |
| --- | --- |
| `discrete_fn` 与 `continuous_fn` 的返回 | 前者四位分别是新状态、新离散状态、输出与 effects；后者第一位是导数，不是新状态 |
| 时间参数 | 第一个参数是当前时间，记录时的第二个参数才是步末时间，两者差一个 `dt` |
| 记录前转换类型 | `Recorder` 接受 DM、JAX 数组和 Tensor，在记录边界转换为主机 NumPy；求导时保留原生 Tensor |
| 回读用同一个模型 | `Loader` 需要编译后的 `model` 才能把列名映射回路径 |
| 忘记传 `xd` | 即使模型没有离散状态，也要把 `model.xd.build()` 的结果按签名传入 |

## 这一章用到的 API

- [`model.discrete_fn`、`model.continuous_fn`](/api/core/runtime/index)：求值入口
- [`model.y`](/api/core/runtime/index)：按路径读取输出
- [`Recorder`、`Loader`](/api/std/runtime/record/index)：记录与回读

## 相关页面

- [初值、输入与参数](/guide/components/f16/02-state-input)：推进所需的输入
- [地面、风与扰动](/guide/components/f16/04-scenarios)：按场景组合输入
- [记录与回读](/guide/runtime/recording)：列名、批量回读与筛选
