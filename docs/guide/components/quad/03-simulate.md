# 推进与记录

单速率离线仿真直接调用 `discrete_fn`，不需要调度器。把返回的状态、反馈和诊断一起交给 Recorder，时间写积分端点。

## 最小可运行

```python
from fr_quad import read_observation

for step in range(300):
    x, xd, y, effects = model.discrete_fn(step * 0.01, x, xd, u, p)
observation = read_observation(model, y, clean=True)
print(observation.position_ned, observation.velocity_ned)
```

`discrete_fn` 返回 `DiscreteResult(x_next, xd_next, y, effects)`，不修改入参。只求当前导数时使用 `continuous_fn`，返回 `ContinuousResult(xdot, xd_next, y, effects)`。四元数存储四维、导数切空间三维，因此本模型 `n_x=17`、`n_xdot=16`。

## 按路径读输出

根只有 `Root::clean_y` 与 `Root::y` 两个 19 维物理向量，打包输出长度为 38。`read_observation` 默认读取加噪测量，`clean=True` 读取无噪声物理观测，并在主机边界转换成不可变 `Observation`。

| 通道    | 含义                           | 单位  |
| ------- | ------------------------------ | ----- |
| `0:3`   | NED 位置                       | m     |
| `3:6`   | NED 速度                       | m/s   |
| `6:9`   | roll/pitch/yaw                 | rad   |
| `9:12`  | FRD 角速度                     | rad/s |
| `12:15` | FRD 比力，排除重力、包含接触力 | m/s²  |
| `15:19` | FR/RL/FL/RR 转速               | rpm   |

原始四元数、机体速度等从状态读取，诊断从 effects 读取：

```python
from fr_quad import QuadPaths

paths = QuadPaths()
state = model.x.read(x, by="path")
diagnostics = model.effects.read(effects, by="path")
print(state[paths.x.quat])
print(diagnostics[paths.effects.ground_normal_forces])
```

气动载荷由 `Root.aero::force_body`、`Root.aero::moment_body` 拥有；根不重复声明。质量、惯量、风和接触诊断通过 `paths.effects` 定位。模型使用工具不缓存向量下标。

## 记录与回读

<<< @/../models/fr_quad/examples/simulate.py#03-simulate-1

位置的原始状态列从 `x` 读取，观测从 `y` 读取：

```python
from fly_ruler_std.runtime.record import Loader

loader = Loader("results/quad_nominal", filename="simulation", model=model)
pos_ned = loader.get_x("Root.rb::pos_ned")
measurement = loader.get_y("Root::y")
```

本模型没有离散状态；带离散状态的父系统应遵守[状态与采样时序](/guide/concepts/state-timing)，不要用新提交的历史状态重新解释端点输出。

## 六个示例脚本

在 `models/fr_quad` 执行：

| recipe                      | 演示                         |
| --------------------------- | ---------------------------- |
| `just example-simulate`     | 3 s 标称仿真与记录           |
| `just example-free-fall`    | 从 10 m 无动力下落 5 s       |
| `just example-disturbances` | 指令与风场景各推进 0.1 s     |
| `just example-trim`         | 电机部分配平与物理反馈线性化 |
| `just example-backends`     | NumPy、CasADi、可选 JAX 对照 |
| `just example-inspect`      | 模型布局与 Graph             |

`just test-examples` 运行全部离线脚本，并对 inspect 使用 `--no-graph`。

## 边界与坑

| 现象 | 处理 |
| --- | --- |
| 在 y 中找不到四元数或接触力 | 四元数从 x、接触力从 effects 读取 |
| 记录列无法读取 | 使用与记录相同布局的模型，并选择正确变量空间 |
| 希望保持 JAX 原生数组 | 使用变量视图；`read_observation` 是显式主机转换 |

## 这一章用到的 API

- [初始化与观测](/api/quad/init)：`Observation`、`read_observation`
- [布局目录](/api/quad/layout)：状态、输出和诊断路径
- [记录与回读](/guide/runtime/recording)：Recorder 与 Loader
