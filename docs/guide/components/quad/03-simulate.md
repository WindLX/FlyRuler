# 推进与记录

编译结果给出的是一组纯函数：推进一步、只算导数、把结果按路径读回。这一章讲清两个函数的返回结构与副作用约定、输出的完整路径，以及把一次仿真落盘再读回的流程。

对应示例：`models/fr_quad/examples/simulate.py`、`models/fr_quad/examples/free_fall.py`、`models/fr_quad/examples/disturbances.py`。

## 最小可运行

```python
dt = 0.01
x, xd = x0, xd0
for step in range(300):
    x, xd, y, effects = model.discrete_fn(step * dt, x, xd, u0, p0)

output = model.y.read(y, by="path")
print(output["Root::pos_ned"], output["Root::vel_ned"])
```

两个函数的分工是固定的：

| 函数 | 返回 | 用途 |
| --- | --- | --- |
| `model.discrete_fn(t, x, xd, u, p)` | `DiscreteResult(x_next, xd_next, y, effects)` | 推进一步，同时更新连续状态与离散状态，不修改传入的数组 |
| `model.continuous_fn(t, x, xd, u, p)` | `ContinuousResult(xdot, xd_next, y, effects)` | 只算导数，不推进状态 |

因为不修改入参，循环里可以直接把返回值赋回 `x`、`xd`；想比较一步内的状态变化（例如几个扰动场景谁更剧烈），用 `continuous_fn` 取 `xdot` 更方便：

<<< @/../models/fr_quad/examples/disturbances.py#03-simulate-1

## 按路径读输出

`model.y.read(y, by="path")` 返回一个以完整路径为键的字典，模型输出的分组如下：

| 分组 | 完整路径 |
| --- | --- |
| 运动状态 | `Root::pos_ned`、`Root::vel_ned`、`Root::vel_body`、`Root::quat`、`Root::omega_body`、`Root::euler` |
| 转子 | `Root::rpm` |
| 气流与比力 | `Root::specific_force_body`、`Root::wind_body`、`Root::air_velocity_body` |
| 地面诊断 | `Root::ground_force_body`、`Root::ground_moment_body`、`Root::ground_penetrations`、`Root::ground_normal_forces`、`Root::ground_longitudinal_forces`、`Root::ground_lateral_forces`、`Root::ground_contact_count` |
| 传感器 | `Root::clean_y`（真值）与 `Root::y`（加噪后的 19 维测量） |

比力取气动力与地面力之和除以质量，排除重力、包含地面支撑力。跨后端时先用 `model.to_numpy(...)` 把结果逐个转成宿主 NumPy，再用同一套路径读回：

```python
y_host = model.to_numpy(y)
print(model.y.read(y_host, by="path")["Root::rpm"])
```

## 记录与回读

`Recorder` 按编译后的布局解释数组，落盘成 Parquet 与一份 JSON 说明；`Loader` 需要同一个模型实例，才能把列名还原成完整路径：

<<< @/../models/fr_quad/examples/simulate.py#03-simulate-1

读回时用 `get_y("Root::pos_ned")` 之类的接口按路径取列：

```python
from fly_ruler_std.runtime.record import Loader

loader = Loader("results/quad_nominal", filename="simulation", model=model)
pos_ned = loader.get_y("Root::pos_ned")
```

记录哪些量、`record` 的每个参数与文件结构见[记录与回读](/guide/runtime/recording)。

## 六个示例脚本

命令都在 `models/fr_quad/` 目录下执行：

| 脚本 | recipe | 演示 |
| --- | --- | --- |
| `examples/simulate.py` | `just example-simulate` | 初值构造、参数默认值与 `Recorder` 记录流程 |
| `examples/free_fall.py` | `just example-free-fall` | 无动力从 10 m 下落 5 s、触地与稳定 |
| `examples/disturbances.py` | `just example-disturbances` | 悬停、滚转、俯仰、总距与北风五个场景的一步响应 |
| `examples/trim_linearize.py` | `just example-trim` | 悬停配平与 A、B、C、D |
| `examples/backend_compare.py` | `just example-backends` | NumPy、CasADi 与可选 JAX 的编译耗时与数值偏差 |
| `examples/inspect_model.py` | `just example-inspect` | 产物路径、缓存命中与各变量向量的完整路径清单 |

六个脚本串行运行用 `just test-examples`。完整的记录与回读流程另见[混合系统实作](/guide/tutorials/hybrid-system)。

## 边界与坑

| 现象 | 原因 |
| --- | --- |
| 推进结果里位置不动 | `Root::force_body` 由模型内部组装，检查是否打开了地面接触、指令与风是否给到 |
| 记录读不回 | `Loader` 必须拿到编译同一个模型的实例，否则列名无法还原成完整路径 |
| 后端之间数值不同 | 先统一初值、输入与 `dt`；JAX 默认使用 float32，需要高精度参考时再显式启用 x64 |
| `effects` 里找不到某个量 | `effects` 只包含模型声明过的派生量，其余量从 `y` 或状态向量读 |
| 想按位置下标读写 | 内部排列由编译结果决定，用完整路径读写，不要依赖下标 |

## 这一章用到的 API

- [quad 系统](/api/quad/system)：`QuadSystem` 导出的根输出
- [core 运行期与变量视图](/api/core/runtime/index)：`discrete_fn`、`continuous_fn`、`to_numpy` 与 `read(..., by="path")`
- [std 记录与回读](/api/std/runtime/record/index)：`Recorder`、`AsyncRecorder`、`Loader`
- [记录与回读](/guide/runtime/recording)：记录参数与文件结构
