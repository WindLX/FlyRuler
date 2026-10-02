# evtol：eVTOL 模型

`fr_evtol` 是 FlyRuler 的 eVTOL 模型包，当前覆盖机体常量、四通道控制限幅与一阶执行机构，并把根输入、执行机构与 std 的六自由度刚体块接成一个可编译的系统。推进与气动力还没有落地：执行机构的实际位置已经导出，但还没有映射成刚体载荷，机体力与力矩暂由调用方通过根输入提供，所以它还不是自洽的六自由度模型。

模型复用 std 的刚体方程，坐标系与其它模型一致：NED/FRD，机体 z 轴向下，姿态为 scalar-first 四元数 `[w, x, y, z]`；质量、位置、速度、力与力矩等公开量统一采用 SI 单位。

## 用途

| 你想要的能力 | 入口 |
| --- | --- |
| 四通道一阶执行机构，顺序为 `thrust_N`、`ele_rad`、`ail_rad`、`rud_rad` | `fr_evtol.blocks.eVTOLActuator` |
| 机体质量、机翼几何、惯量与推进常量 | `fr_evtol.config.eVTOLPlantConstants` |
| 四通道控制限幅、速率与增益 | `fr_evtol.config.eVTOLControlLimits` |
| 初始位置、机体系速度、姿态与控制量 | `fr_evtol.config.eVTOLInitialCondition` |
| 顶层配置聚合 | `fr_evtol.config.eVTOLConfig` 与 `eVTOLConfig.default()` |
| 系统装配，包含执行机构与刚体块 | `fr_evtol.system.eVTOLSystem` |
| 旋翼控制分配 | 目前还没有：5 个旋翼只在配置里参数化 |
| 气动力与推进力闭环 | 目前还没有：没有对应的块与连接 |

## 安装

模型包是仓库根目录 uv workspace 的成员，`requires-python` 为 3.12 及以上，运行时依赖 `fly-ruler`、`numpy` 与 `pydantic>=2.13.4`。在仓库根目录执行：

```bash
just setup
```

之后从各子模块导入：

```python
from fr_evtol.blocks import eVTOLActuator
from fr_evtol.config import eVTOLConfig
from fr_evtol.system import eVTOLSystem
```

手柄闭环的可选依赖由 `just setup-stick` 单独引入，它会把 fly-stick 与 proto 的 Python 绑定装进当前环境；这项依赖不作为模型安装或测试的前置条件。

## 使用范式

### 用执行机构块搭最小系统

`eVTOLActuator` 返回 std 的 `SimpleActuator` 实例，输入端口是 `command`，状态是 `position`，输出是 `position_out`。把根输入接到 `command`，再导出实际位置，就得到一个可以编译的最小系统：

```python
import fly_ruler_core as fr
from fr_evtol.blocks import eVTOLActuator
from fr_evtol.config import eVTOLConfig

config = eVTOLConfig.default()


@fr.system
def System() -> None:
    u = fr.input("u", (4,))
    actuator = eVTOLActuator(config.limits, name="actuator")
    u >> actuator.command
    fr.export(control_actual=actuator.position_out)
```

块名 `actuator` 决定完整路径：状态是 `Root.actuator::position`，根输入是 `Root::u`，根输出是 `Root::control_actual`。

### 编译

编译按 core 的标准流程进行：

```python
model = fr.Compiler(
    fr.CompilerSpec(integrator="euler", dt=0.01, cache_policy="rebuild")
).compile(System.build("Root"))
```

`CompilerSpec` 的其它字段与默认值见[编译与后端](../concepts/compilation.md)。

### 系统的能力边界

`eVTOLSystem` 把根输入 `u` 接到 `actuator.command`，把 `force_body`、`moment_body` 接到 `eom`，因此可以编译：用默认配置编译得到 `n_x=17`、`n_u=10`、`n_p=19`、`n_y=27`。边界在于执行机构的 `position_out` 只被导出、还没有映射成刚体载荷，推进与气动力块也没有实现：

> [!NOTE]
>
> 刚体块只接受机体力与力矩输入，本系统没有接入重力块。要推进状态，调用方得自己把载荷写进 `Root::force_body` 与 `Root::moment_body`，否则它们保持零，刚体不会有实际的飞行响应。

## 示例

`models/fr_evtol/examples/fly_stick_profiles/t16000m.toml` 是 Thrustmaster T.16000M 的手柄配置，只给出轴、按键与帽键到 `ABS_*`、`BTN_*` 别名的映射。`models/fr_evtol/examples/` 下目前没有可运行脚本，`models/fr_evtol/justfile` 里也没有示例 recipe。

## 排障

| 现象 | 先查什么 |
| --- | --- |
| 编译后刚体不动 | 刚体块只吃 `Root::force_body` 与 `Root::moment_body`，没有接入重力块；不写这两个根输入就没有载荷 |
| 找不到完整模型 | 目前只有执行机构块与 std 刚体块，推进与气动力块还没有实现 |
| 旋翼数量或推力上限对不上 | 直径、最大推力、最小推力与推力系数在 `eVTOLPlantConstants` 里按 5 元素列表给出，`RPMMax` 默认为 `None` |
| 控制限幅量级不对 | `eVTOLControlLimits` 的推力限幅按本机标定：上限是 `sum(Tmax)=483.777 N`（推重比 2.354），下限为 0，速率取 2 倍满推；`gains` 仍是示例值 |
| 初值不符合地面状态 | `eVTOLInitialCondition` 默认取地面静止加悬停推力 205.506 N，只对默认质量 20.97 kg 成立 |
| 通道顺序对不上 | 四通道顺序固定为 `thrust_N`、`ele_rad`、`ail_rad`、`rud_rad`；`lower`、`upper`、`rates` 与 `gains` 都按这个顺序 |

## 相关页面

- [evtol 实现](../../dev/components/evtol.md)：当前结构、公开接口与验证入口
- [std 组件](std.md)：`SimpleActuator` 与 `RigidBody6DOFQuaternion` 的来源
- [安装](../installation.md)：环境与工作区设置
- [API 参考](../../api/evtol/index.md)：`fr_evtol` 的签名与默认值
