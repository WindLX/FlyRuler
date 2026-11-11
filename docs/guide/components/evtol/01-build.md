# 组装与编译

`eVTOLSystem` 把根输入、执行机构与 std 刚体块接成一个可编译的系统。这一章给出配置入口、编译流程与编译结果，以及现在装配到哪一步。

## 最小可运行

```python
from fly_ruler_core import runtime

from fly_ruler_core import ModelSettings, artifacts, compiler
from fr_evtol.config import eVTOLConfig
from fr_evtol.system import eVTOLSystem

cfg = eVTOLConfig.default()
program = compiler.prepare(
    eVTOLSystem.build("Root", cfg), settings=ModelSettings(integrator="rk4", dt=0.01)
)
target_program = compiler.compile(program)
model = runtime.bind(target_program)
```

`eVTOLSystem` 是 `@fr.system` 装饰的装配函数，`build` 的第一个位置参数是顶层实例名，它决定所有完整路径的根：

```python
builder = eVTOLSystem.build("Root", cfg)
```

要把它嵌进另一个 `@fr.system`，用 `eVTOLSystem("Root", cfg)` 形式实例化子系统，此时它返回的是子系统句柄，而不是顶层 builder。

## 配置

`eVTOLConfig` 只有三个字段，`eVTOLConfig.default()` 返回全默认实例：

| 字段 | 类型 | 内容 |
| --- | --- | --- |
| `constants` | `eVTOLPlantConstants` | 质量 20.97 kg、机翼几何、惯量、5 个旋翼的直径与推力上下限 |
| `limits` | `eVTOLControlLimits` | 四通道控制上下限、速率与增益 |
| `initial` | `eVTOLInitialCondition` | 位置、机体系速度、欧拉角、角速度与初始控制量 |

配置没有 TOML 装载入口，要改哪一项就构造对应的嵌套模型再聚合。

## 装配了什么

```mermaid
flowchart LR
  U["Root::u (4)<br/>thrust_N, ele_rad, ail_rad, rud_rad"] -->|command| A["actuator<br/>eVTOLActuator"]
  A -->|position_out| Y["Root::control_actual"]
  F["Root::force_body / moment_body<br/>由调用方提供"] --> E["eom<br/>RigidBody6DOFQuaternion"]
  E --> S["状态导出<br/>pos_ned, vel_body, vel_ned, quat, omega_body, euler"]
  A -.->|"载荷映射待接入"| E
```

装配函数创建两个块：`eVTOLActuator(config.limits, name="actuator")` 是 std `SimpleActuator` 的四通道路由，`RigidBody6DOFQuaternion("eom", ...)` 复用 std 的六自由度方程，质量、惯量与惯量逆在构造时从 `config.constants` 传入。根输入 `u` 接到 `actuator.command`，`force_body` 与 `moment_body` 直接接到 `eom`。

编译结果：

| 项     | 值                                                       |
| ------ | -------------------------------------------------------- |
| `n_x`  | 17（刚体 13 + 执行机构 4）                               |
| `n_xd` | 0                                                        |
| `n_u`  | 10（`Root::u` 4 + `force_body` 3 + `moment_body` 3）     |
| `n_p`  | 19（`Root.eom::mass` 1 + `inertia` 9 + `inertia_inv` 9） |
| `n_y`  | 27（八条输出路径）                                       |

`model.u.keys` 按声明顺序返回 `["Root::force_body", "Root::moment_body", "Root::u"]`，不要假设它按字母序排列。

## 编译选项

| 选项 | 说明 |
| --- | --- |
| `integrator` | `"rk4"` 或 `"euler"`，示例与测试用 `"rk4"` |
| `dt` | 步长，测试用 `0.01` |
| `target` | 默认 CasADi；其它后端见[代码生成与后端](/guide/components/core/05-codegen) |
| `OperationContext.store` | 显式持久缓存目录；不指定时使用临时产物 |
| `OperationContext.cache` | 产物复用策略；声明内容参与身份 |

## 边界与常见坑

| 情况 | 说明 |
| --- | --- |
| 块输入没有来源 | 编译会报 `unconnected_block_input`，装配函数里的每个输入端口都必须接到根输入或上游输出 |
| 刚体不动 | `Root::force_body` 与 `Root::moment_body` 缺省为零，系统也没接重力块，不写就没有载荷 |
| 包根导入失败 | `fr_evtol/__init__.py` 是空文件，公开名字要从 `fr_evtol.config`、`fr_evtol.system`、`fr_evtol.blocks` 导入 |
| 推力限幅量级 | 上限取 5 台旋翼最大推力之和（约 483.8 N，推重比约 2.35），不是固定常量 |
| 没有示例脚本 | `models/fr_evtol/examples/` 下只有手柄配置，没有可运行脚本，也没有 example recipe |

## 这一章用到的 API

- [`eVTOLSystem`](/api/evtol/system)：系统装配
- [`eVTOLConfig`](/api/evtol/config)：顶层配置
- [`compiler.prepare`、`compiler.compile`、`ModelSettings`](/api/core/compiler/index)：编译入口

## 相关页面

- [初值、输入与参数](/guide/components/evtol/02-state-input)：编译结果怎么喂
- [能力边界与扩展](/guide/components/evtol/04-boundaries)：现在缺什么
- [evtol 实现](/dev/components/evtol/01-architecture)：装配细节
