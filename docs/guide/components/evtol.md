# evtol：可编译的 eVTOL 骨架

`fr_evtol` 是 FlyRuler 的 eVTOL 模型包，当前覆盖机体常量、四通道控制限幅与一阶执行机构，并把根输入、执行机构与 std 的六自由度刚体块接成一个能编译、能推进的系统。推进与气动力还没有落地：执行机构的实际位置已经导出，但还没有映射成刚体载荷，机体力与力矩由调用方通过根输入提供。

> [!NOTE]
>
> 这个模型还不是自洽的六自由度模型。要看到飞行响应，你必须自己写 `Root::force_body` 与 `Root::moment_body`；系统没有接入重力块，留空则刚体不受任何载荷。

坐标系与其它模型一致：NED/FRD，姿态为 scalar-first 四元数 `[w, x, y, z]`，公开量统一采用 SI 单位。

## 用途

| 你想要的能力 | 在哪一章 |
| --- | --- |
| 编译一个 eVTOL 骨架系统，拿到状态与执行机构输出 | [组装与编译](/guide/components/evtol/01-build) |
| 按配置构造初值，给三组根输入与运行时参数 | [初值、输入与参数](/guide/components/evtol/02-state-input) |
| 用调用方提供的机体力与力矩推进刚体并记录 | [推进与记录](/guide/components/evtol/03-simulate) |
| 了解现在有什么、缺什么、往哪里补 | [能力边界与扩展](/guide/components/evtol/04-boundaries) |
| 旋翼控制分配、气动力与推进力闭环 | 尚未实现，见[能力边界与扩展](/guide/components/evtol/04-boundaries) |

## 安装

模型包是仓库根 uv workspace 的成员，`requires-python` 为 3.12 及以上，运行时依赖 `fly-ruler`、`numpy` 与 `pydantic>=2.13.4`。安装见[安装与准备](/start/installation)，在仓库根目录执行：

```bash
just setup
```

包根没有聚合导出，按子模块导入：

```python
from fr_evtol.blocks import eVTOLActuator
from fr_evtol.config import eVTOLConfig
from fr_evtol.system import eVTOLSystem
```

手柄闭环的可选依赖由 `just setup-stick` 单独引入，它会把 fly-stick 与 proto 的 Python 绑定装进当前环境；这项依赖不作为模型安装或测试的前置条件。

## 最小闭环

```python
from fly_ruler_core import runtime

import numpy as np
from fly_ruler_core import ModelSettings, artifacts, compiler
from fr_evtol.config import eVTOLConfig
from fr_evtol.system import eVTOLSystem

cfg = eVTOLConfig.default()
program = compiler.prepare(
    eVTOLSystem.build("Root", cfg), settings=ModelSettings(integrator="rk4", dt=0.01)
)
target_program = compiler.compile(program)
model = runtime.bind(target_program)
state = model.x.build(
    {
        "Root.eom::pos_ned": np.asarray(cfg.initial.pos_ned),
        "Root.eom::vel_body": np.asarray(cfg.initial.vel_body),
        "Root.eom::quat": np.asarray(cfg.initial.quat),
        "Root.eom::omega_body": np.asarray(cfg.initial.omega_body),
    }
)
inputs = model.u.build(
    {
        "Root::u": np.asarray(cfg.initial.control),
        "Root::force_body": np.array([0.0, 0.0, -cfg.constants.mass * 9.8]),
        "Root::moment_body": np.zeros(3),
    }
)
state, _, outputs, _ = model.discrete_fn(
    0.0, state, model.xd.build(), inputs, model.p.default()
)
```

默认配置编译后是 `n_x=17`、`n_u=10`、`n_p=19`、`n_y=27`。`Root::force_body` 在初始单位姿态下沿 FRD 的 `-z` 施加净向上力；刚体向上加速，NED 位置的第三分量减小。

## 教程目录

| 章 | 内容 |
| --- | --- |
| [01 组装与编译](/guide/components/evtol/01-build) | 配置、装配、编译选项与产物 |
| [02 初值、输入与参数](/guide/components/evtol/02-state-input) | 17 元状态、三组根输入、19 个运行时参数 |
| [03 推进与记录](/guide/components/evtol/03-simulate) | 调用方提供载荷的推进方式与记录回读 |
| [04 能力边界与扩展](/guide/components/evtol/04-boundaries) | 已落地与未落地能力、扩展点与验证命令 |

## 相关页面

- [evtol 实现](/dev/components/evtol)：分层、公开接口与验证入口
- [std 组件](/guide/components/std)：`SimpleActuator` 与 `RigidBody6DOFQuaternion` 的来源
- [core 组件](/guide/components/core)：编译与后端
- [安装与准备](/start/installation)：环境与工作区设置
