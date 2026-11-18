# 初值、输入与参数

用物理量指定初态，再由 SDK 变量视图打包为后端数组。`QuadPaths` 同时适用于独立模型和嵌套实例，不需要维护向量下标。

## 最小可运行

```python
from fr_quad import build_initial_state, build_input

x = build_initial_state(model, cfg, altitude_agl_m=1.0, motor_rpm=0.0)
xd = model.xd.build()
u = build_input(model, (-1.0,) * 4)
p = model.p.default()
```

`build_initial_state` 接收主机数值，返回运行后端原生数组。`build_input` 不转 NumPy，可以用于 JAX `jit/vmap` 和 CasADi SX/MX；调用方保证数值有限，形状由 SDK 校验。

## 初值

默认初态从 std 静态地面姿态求解，再向上移动 `altitude_agl_m`，速度和角速度为零。距离必须有限非负；零距离表示静态弹簧预压位置，不是未压缩接触点恰好碰地。默认转速为 `5271.2117152035735 rpm`，是原标称近似悬停值；只有 `motor_rpm=0` 且运行时质量、重力为标称值时，地面初态才平衡。

明确给出重心位置与姿态时：

```python
x = build_initial_state(
    model, cfg,
    position=(0.0, 0.0, -10.0),
    velocity_body=(2.0, 0.0, 0.0),
    quaternion=(1.0, 0.0, 0.0, 0.0),
    rates_body=(0.0, 0.0, 0.0),
    motor_rpm=0.0,
)
```

位置使用 NED，速度使用 FRD 地速，角速度使用 rad/s，四元数是 scalar-first BODY-to-NED。给定 `position` 后不再求地面姿态，省略四元数时使用单位姿态；不能同时叠加非零 `altitude_agl_m`。非单位四元数直接报错，不自动归一化。

初始转速与命令是独立物理量，不自动匹配成电机平衡点。需要不同旋翼初始转速或可微初态时，直接使用 SDK 原生入口：

```python
from fr_quad import QuadPaths

paths = QuadPaths()
x = model.x.build({
    paths.x.pos_ned: (0.0, 0.0, -10.0),
    paths.x.quat: (1.0, 0.0, 0.0, 0.0),
    paths.x.motor_rpms: (5000.0, 5100.0, 5200.0, 5300.0),
})
```

## 三个根输入

| 路径 | 维度 | 含义 |
| --- | --- | --- |
| `Root::motor_cmds` | `(4,)` | FR/RL/FL/RR，即右前、左后、左前、右后；名义 `[-1,1]` 映射到 PWM 1000–2000 |
| `Root::wind_ned` | `(3,)` | NED 风速，m/s |
| `Root::sensor_noise` | `(19,)` | 标准化噪声，按物理观测通道逐项缩放 |

省略风与噪声时使用零值。模型不生成随机数；零指令仍对应 PWM 中位，不是电机关闭。

## 运行时参数

| 路径                     | 维度   | 含义                               |
| ------------------------ | ------ | ---------------------------------- |
| `Root.mass::mass_unc`    | `(1,)` | 质量相对扰动                       |
| `Root.mass::inertia_unc` | `(6,)` | `[xx,yy,zz,xy,xz,yz]` 惯量相对扰动 |
| `Root.aero::thrust_unc`  | `(4,)` | 单旋翼推力相对扰动                 |
| `Root.aero::drag_unc`    | `(3,)` | 逐轴阻力相对扰动                   |
| `Root.aero::torque_unc`  | `(4,)` | 单旋翼反扭矩相对扰动               |

实际量按 `1+delta` 缩放。质量与载荷分别使用 `cfg.mass.relative_limit` 和 `cfg.aero.relative_limit`，默认均为 `0.5`。用 `model.p.build` 覆盖指定参数，其他参数保留默认值；重力和地面位置路径也可从 `paths.p` 取得。

## 变量路径从哪儿看

```python
from fr_quad import QuadPaths

paths = QuadPaths("Root.aircraft", io_root="Root")
x = build_initial_state(model, cfg, paths=paths, motor_rpm=0.0)
u = build_input(model, (-1.0,) * 4, paths=paths)
```

这里物理状态位于 `Root.aircraft`，父系统公开输入输出位于 `Root`。父系统需要按相同端口名称转接信号。初始化只写目标实例状态，父系统其他状态和参数沿用 SDK 默认值。`model.x.keys`、`model.u.keys`、`model.p.keys` 是实际路径事实源，`QuadPaths` 不推测显示名称或缓存偏移。

## 边界与坑

| 现象 | 处理 |
| --- | --- |
| 初态不是后端原生可微计算 | `build_initial_state` 是主机入口；变换内用 `model.x.build` |
| 地面初态立即起飞 | 检查非零初始转速和当前命令 |
| 初态位置或姿态不符 | 不要把离地距离当作重心高度；精确位置使用 `position` |
| 嵌套模型找不到路径 | 分别指定实例 `root` 与父级公开 `io_root` |

## 这一章用到的 API

- [初始化与观测](/api/quad/init)：`build_initial_state`、`build_input`
- [布局目录](/api/quad/layout)：`QuadPaths`、通道顺序与维度
- [core 运行期](/api/core/runtime/index)：变量视图与默认值
