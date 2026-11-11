# 初值、输入与参数

模型编译出来之后，运行期要准备三样东西：一条初始状态、一组根输入、一份运行时参数。它们都是平坦的数值向量，用完整路径构造和读取，顺序由编译结果决定，代码里不必关心下标。

对应示例：`models/fr_quad/examples/simulate.py`、`models/fr_quad/examples/disturbances.py`。

## 最小可运行

```python
import numpy as np

from fr_quad import build_initial_state

x = build_initial_state(model, cfg, altitude_agl_m=1.0)
xd = model.xd.build()
u = model.u.build(
    {
        "Root::motor_cmds": np.zeros(4),
        "Root::wind_ned": np.zeros(3),
        "Root::sensor_noise": np.zeros(19),
    }
)
p = model.p.default()
```

`model.xd.build()` 给出离散状态向量（本模型没有离散状态，因此是空向量），`model.p.default()` 给出参数向量的声明默认值，`model.u.build({...})` 把按路径给出的输入打进平坦向量。

## 初值

```python
from fly_ruler_core.runtime import RuntimeInstance


def build_initial_state(
    model: RuntimeInstance,
    cfg: QuadRotorConfig = _DEFAULT_CONFIG,
    *,
    altitude_agl_m: float = 0.0,
    motor_rpm: float | None = None,
) -> np.ndarray: ...
```

`altitude_agl_m` 是**最低配置接触点到地面的间隙**，不是重心高度，必须非负，负值抛 `ValueError`；取默认的 `0.0` 时接触点位于静态弹簧预压位置，重心会因压缩 `mg/(N*k)` 下移。`motor_rpm` 不给就用配置里的标称近似悬停转速 `initial_rpm`；落震与自由落体场景传 `0.0`，否则非零转速会额外产生升力，得到一个非平衡初值。姿态是 scalar-first 单位四元数，速度与角速度为零。

要精确控制初值，直接按路径覆盖：

```python
x = model.x.build(
    {
        "Root.rb::pos_ned": np.array([0.0, 0.0, -10.0]),
        "Root.rb::vel_body": np.zeros(3),
        "Root.rb::quat": np.array([1.0, 0.0, 0.0, 0.0]),
        "Root.rb::omega_body": np.zeros(3),
        "Root.rotor::motor_rpms": np.zeros(4),
    }
)
```

手写初值时别忘掉转速状态：`build_initial_state` 会把它填好，手工构造则要自己给 `Root.rotor::motor_rpms`。

## 三个根输入

| 完整路径 | 维度 | 含义 |
| --- | --- | --- |
| `Root::motor_cmds` | `(4,)` | 归一化电机指令，顺序为右前、左后、左前、右后；`[-1, 1]` 仿射映射到 PWM 1000 与 2000，再裁剪到 `[0, 2400]` |
| `Root::wind_ned` | `(3,)` | NED 风速，m/s；由风块按姿态旋转到机体系 |
| `Root::sensor_noise` | `(19,)` | 标准化噪声样本，逐通道乘标准差后加到真值上 |

所有随机量都是外部输入，模型自身不生成随机数；给全零输入时模型是确定性的，同一个初值必然得到同一个结果。

## 运行时参数

参数是声明好的端口，用 `model.p.build({...})` 覆盖，改它们不用重新编译：

| 完整路径                 | 维度   | 含义                       |
| ------------------------ | ------ | -------------------------- |
| `Root.mass::mass_unc`    | `(1,)` | 质量相对扰动               |
| `Root.mass::inertia_unc` | `(6,)` | 惯量六个独立分量的相对扰动 |
| `Root.aero::thrust_unc`  | `(4,)` | 逐旋翼推力相对扰动         |
| `Root.aero::drag_unc`    | `(3,)` | 逐轴阻力相对扰动           |
| `Root.aero::torque_unc`  | `(4,)` | 逐旋翼反扭矩相对扰动       |

每个扰动都是相对值：实际值按 `1 + delta` 缩放，`delta` 的绝对值上界由 `UncertaintyConfig.relative_limit` 给出（默认 `0.5`，取值在 `(0, 0.5]`）。重力常量等参数同样按路径访问，例如 `Root.gravity::g0`：

```python
p = model.p.default()
by_path = model.p.read(p, by="path")
print(by_path["Root.gravity::g0"])
```

## 变量路径从哪儿看

路径不用背，从编译结果里打印：

```python
for space, paths in (("x", model.x.keys), ("u", model.u.keys), ("y", model.y.keys)):
    print(space, paths)
```

`model.n_x`、`model.n_xd`、`model.n_u`、`model.n_p`、`model.n_y` 给出各向量的长度，`model.x.info(path)` 给出某一路径的 `dim`、`unit`、`slice` 等元数据。

## 边界与坑

| 现象 | 原因 |
| --- | --- |
| 负的 `altitude_agl_m` 直接报错 | 该参数是接触点到地面的间隙，必须非负 |
| 静止状态一开始就下沉 | 间隙为零时重心位于静态弹簧预压后的位置，比初值略低 |
| 初值造好但马上出现升力 | `motor_rpm` 取了默认的标称悬停转速；落震与自由落体应传 `0.0` |
| 手工构造的状态推不动转子 | `Root.rotor::motor_rpms` 没给，四条转速状态保持为零 |
| 覆盖参数没生效 | 参数路径写错会落到未知键上；用 `model.p.keys` 或 `model.p.read(..., by="path")` 核对 |

## 这一章用到的 API

- [quad 系统](/api/quad/system)：`build_initial_state` 与默认接触配置
- [quad 配置](/api/quad/config)：`QuadRotorConfig`、`UncertaintyConfig`、`SensorNoiseConfig`
- [core 运行期与变量视图](/api/core/runtime/index)：`model.x`、`model.u`、`model.p` 与 `read(..., by="path")`
