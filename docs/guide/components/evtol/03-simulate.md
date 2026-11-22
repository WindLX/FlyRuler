# 推进与记录

编译后的模型提供两个求值函数：`discrete_fn` 推进一步，`continuous_fn` 只求当前点的导数。这一章给出调用约定、调用方提供载荷的写法与落盘回读方式。

## 最小可运行

```python
for step in range(100):
    x, xd, y, effects = model.discrete_fn(step * 0.01, x, xd, u, p)
```

`discrete_fn(t, x, xd, u, p)` 返回新的连续状态、离散状态、本步输出与 effects，不修改传入的数组。模型没有离散状态（`model.n_xd` 为 0），但签名要求把 `model.xd.build()` 的结果照传。

只关心导数时用 `continuous_fn`：

```python
xdot, y, _, _ = model.continuous_fn(0.0, x, model.xd.build(), u, model.p.default())
```

## 载荷由调用方提供

系统里没有重力块，也没有推进与气动力：`Root::force_body` 与 `Root::moment_body` 缺省为零，默认静止初态下刚体保持静止。要看到响应，得自己按 FRD 约定拼合力与合力矩。

初始单位姿态时，FRD 的负 z 指向上方。下面施加大小为 `m × 9.8` 的净力，观察刚体向上加速：

```python
mass = cfg.constants.mass
inputs = model.u.build(
    {
        "Root::u": np.asarray(cfg.initial.control),
        "Root::force_body": np.array([0.0, 0.0, -mass * 9.8]),
        "Root::moment_body": np.zeros(3),
    }
)
```

系统不会再叠加重力。若调用方分别建模重力和推力，应先把两者转换到同一机体系，再把矢量和写入 `force_body`。静止、水平且合力与合力矩都为零时，刚体保持静止；执行机构仍会跟随指令。

## 输出分组

共 8 条路径、27 个数值：

| 分组       | 路径                                         | 维度 |
| ---------- | -------------------------------------------- | ---- |
| 姿态与运动 | `Root::pos_ned`、`vel_body`、`vel_ned`       | 3    |
|            | `Root::quat`                                 | 4    |
|            | `Root::omega_body`、`euler`                  | 3    |
| 执行机构   | `Root::control_actual`、`control_actual_deg` | 4    |

按路径取值：

```python
final = model.y.read(y, by="path")
print(final["Root::pos_ned"], final["Root::control_actual"])
```

`Root::control_actual` 是执行机构限速率跟踪后的位置：给一个超过 `thrust_rate_limit` 的推力阶跃，它不会一步到位，`control_actual[0]` 介于零位与指令之间。

## 记录与回读

```python
from pathlib import Path

from fly_ruler_std.runtime.record import Loader, Recorder

output_dir = Path("results") / "evtol_skeleton"
recorder = Recorder(model, output_dir)
for step in range(100):
    x, xd, y, effects = model.discrete_fn(step * 0.01, x, xd, u, p)
    recorder.record(step, (step + 1) * 0.01, x=x, xd=xd, y=y, u=u, p=p, effect=effects)
recorder._save("skeleton")

loader = Loader(output_dir, filename="skeleton", model=model)
pos_ned = loader.get_y("Root::pos_ned")
```

`Recorder` 按编译后的布局解释数组并落盘成 Parquet 与元数据，列名是「类别:完整路径[分量]」；`Loader` 与 `model.y.read` 都按完整路径取值。批量回读与时间区间筛选见[记录与回读](/guide/runtime/recording)。

## 现在能推进什么

| 场景 | 能否直接做 | 说明 |
| --- | --- | --- |
| 常值力与力矩下的刚体响应 | 可以 | 直接写 `force_body` 与 `moment_body` |
| 姿态相关的推力闭环 | 可以但要自己写 | 需要调用方根据当前姿态计算机体载荷 |
| 旋翼推力分配 | 不能 | 没有旋翼模型，`Root::u` 的推力通道只经过执行机构 |
| 气动力、重力、地面与风 | 不能 | 系统中没有对应块，需要自己提供全部载荷或扩展装配函数 |
| 配平与线性化 | 不能 | 系统没有自洽的动力学右侧，配平求解器没有可用的约束对象 |

## 边界与常见坑

| 情况 | 说明 |
| --- | --- |
| `discrete_fn` 与 `continuous_fn` 的返回 | 前者四位分别是新状态、新离散状态、输出与 effects；后者第一位是导数，不是新状态 |
| 忘记载荷 | 默认静止初态不传载荷时刚体保持静止，容易误判成「模型坏了」 |
| 时间参数 | `discrete_fn` 第一个参数是当前时间，记录时的第二个参数才是步末时间，两者差一个 `dt` |
| 回读用同一个模型 | `Loader` 需要编译后的 `model` 才能把列名映射回路径 |
| 忘记传 `xd` | 即使 `model.n_xd` 为 0，也要把 `model.xd.build()` 的结果按签名传入 |

## 这一章用到的 API

- [`model.discrete_fn`、`model.continuous_fn`](/api/core/runtime/index)：求值入口
- [`model.y`](/api/core/runtime/index)：按路径读取输出
- [`Recorder`、`Loader`](/api/std/runtime/record/index)：记录与回读

## 相关页面

- [初值、输入与参数](/guide/components/evtol/02-state-input)：推进所需的输入
- [能力边界与扩展](/guide/components/evtol/04-boundaries)：缺哪些块、怎么补
- [记录与回读](/guide/runtime/recording)：列名、批量回读与筛选
