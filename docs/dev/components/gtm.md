# gtm 实现：配置派生、装配与气动表

`fr_gtm` 把 NASA Generic Transport Model 的公开数据组织成 FlyRuler 系统：气动表、发动机模型与质量特性各自成块，刚体运动复用 std 的六自由度块，系统根只负责语义接线。这一页给出分层与阅读顺序，实现细节按章展开。使用方式见 [gtm 组件](/guide/components/gtm)。

## 分层

```mermaid
flowchart TB
    config["GTMConfig：尺度、构型与各分系统配置"]
    system["GTMSystem：装配块与连接"]
    blocks["Aero、Engine、Mass、Sensor、Wind"]
    std["std：SimpleActuator、RigidBody6DOFQuaternion、DrydenTurbulence、SteadyWind、WindShear"]
    ir["系统 IR"]
    config --> system
    system --> blocks
    system --> std
    blocks --> ir
    std --> ir
```

配置生成、系统装配与块实现分层：`GTMConfig.default` 让所有嵌套配置在同一尺度与构型下自洽，`GTMSystem` 只写块实例与连接，气动表方向、单位转换与符号约定留在各块内部。

## 章节导览

| 章 | 回答的问题 |
| --- | --- |
| [01 装配与语义边界](/dev/components/gtm/01-architecture) | 配置怎么派生，七个块怎么接，哪些约定不能打破 |
| [02 块方程与气动数据](/dev/components/gtm/02-aero-data) | 气动表、发动机、风与传感器各自实现什么，参数从哪儿来 |
| [03 验证与扩展](/dev/components/gtm/03-verification) | 改动哪一块先跑什么，冻结参考与跨后端回归怎么用 |

## 公开接口

公开名称由 `models/fr_gtm/src/fr_gtm/__init__.py` 的 `__all__` 决定：

| 分组 | 代表名字 | 说明 |
| --- | --- | --- |
| 系统入口 | `GTMSystem` | 装配默认 25 维状态、21 通道观测的根系统，根输入为 `Root::u`、`Root::d`、`Root::n` |
| 配置 | `GTMConfig`、`Mode`、`AircraftConfig`、`WindConfig`、`UncertaintyConfig`、`EngineConfig`、`EngineLagConfig`、`FirstOrderEngineLagConfig`、`ActuatorConfig`、`AeroConfig`、`SensorConfig` 及细分配置类 | 尺度、构型、表格与分系统参数 |
| 初值 | `build_initial_state`、`build_ground_initial_state` | 平飞默认状态与跑道坐标系下的滑行、接地状态 |
| 维度 | `XDIM`、`UDIM`、`DDIM`、`NDIM`、`PDIM`、`YDIM` | 状态、输入、扰动、噪声、参数与观测维度常量 |
| 手柄与 Proto | `StickAxes`、`airdata_angles_to_proto_radians` | 手柄轴归一化与气流角单位投影 |

逐条签名见[API 参考](/api/gtm/index)，块级参考见[块 API](/api/gtm/blocks/index)。

## 与 std、core 的边界

- std 提供作动器、六自由度刚体积分、大气、风切变、Steady 风、Dryden 紊流与地面接触；GTM 特有的气动表与符号处理不上升为通用能力。
- core 提供声明 API、编译与四个后端、产物存储与变量视图；`blocks/` 下不出现 NumPy、CasADi 或 JAX 的分支。
- 参数化用 pydantic 加 TOML，编译器把配置烘进生成代码，运行时可控的只有 33 维参数向量。

## 相关页面

- [gtm 组件](/guide/components/gtm)：安装、使用范式与排障
- [gtm 配置参考](/api/gtm/config)：公开签名与示例
- [开发者手册](/dev/index)：分层与验证入口
