# gtm 实现：建模、参数与验证

`fr_gtm` 把 NASA Generic Transport Model 的公开数据组织成 FlyRuler 系统：气动表、发动机模型与质量特性各自成块，刚体运动复用 std 的六自由度块，系统根只负责语义接线。这页说明这套实现的架构、公开接口、扩展点与验证入口。使用方式见[gtm 组件](../../guide/components/gtm.md)。

## 架构原理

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

配置生成、系统装配与块实现分层：`GTMConfig.default` 负责让所有嵌套配置在同一尺度与构型下自洽，`GTMSystem` 只写块实例与连接，气动表方向、单位转换与符号约定留在各块内部。

**配置层**是 pydantic 模型树。`GTMConfig` 聚合 `AircraftConfig`、`WindConfig`、`UncertaintyConfig`、`EngineConfig`、`ActuatorConfig`、`AeroConfig`、`SensorConfig` 与可选的 `GroundContactConfig`。`default` 是唯一的派生入口：切换全尺寸或缩比、切换四种 flap/gear 构型都要重新调用它，因为 `is_fullscale` 与 `mode` 参与表格选型，无法用运行时参数覆盖。`from_toml` 从稀疏 TOML 覆盖字段，`aircraft` 段变化会重新派生发动机、不确定度与气动配置。气动表来自包内资源 `models/fr_gtm/src/fr_gtm/data/aero_tables.npz`，表字段是 `Field(exclude=True)` 缓存，因此系统序列化后只保留资源引用。

**系统层**是 `system.py` 里的 `GTMSystem`。它把作动器、风、质量、气动、发动机、刚体与传感器连成 25 维状态、21 通道观测的模型，把高度接成 `-pos_ned[2]`，并把 `Wind` 拆成 `WindParams`、`WindShear`、`SteadyWind`、`DrydenTurbulence` 四部分。地面接触是可选项，只有在 `cfg.ground.enabled` 时才挂上 `GroundContact`。

**块层**是 `blocks/` 下的 `Aero`、`Engine`、`Mass`、`Sensor`、`Wind`，全部用 core 的声明 API 写成，不直接接触 NumPy、CasADi 或 JAX。

### 语义边界

- **坐标与姿态约定固定**：导航系用 NED，机体系用 FRD，四元数为 scalar-first，高度是 `-pos_ned[2]`。
- **角度内外有别**：对外接口用度，块内计算用弧度；风参数的公开单位是弧度，冻结参考轨迹里存的是度。
- **随机量都是外部输入**：Dryden 噪声、传感器噪声与参数不确定度从 `d`、`n` 与 `p` 进入，全零输入下模型确定。
- **遥测不进入反馈**：`feedback_y` 只含 17 个物理量，四个作动器指令遥测被排除，控制器可以嵌在外面。
- **气动表不整表加载**：表按需取用，方向与单位转换在块内完成，不在顶层系统里补正。
- **模型特有逻辑留在模型侧**：std 提供作动器、大气、风与刚体方程，GTM 特有的表格与符号处理不上升为通用能力。

## 公开接口

公开名称由 `models/fr_gtm/src/fr_gtm/__init__.py` 的 `__all__` 决定，按用途分组如下。

| 分组 | 代表名字 | 说明 |
| --- | --- | --- |
| 系统入口 | `GTMSystem` | 装配 25 维状态、21 通道观测的根系统，输入为 `Root::u`、`Root::d`、`Root::n` |
| 配置 | `GTMConfig`、`Mode`、`AeroConfig`、`AircraftConfig`、`EngineConfig`、`WindConfig`、`SensorConfig`、`ActuatorConfig`、`UncertaintyConfig`、`ReynoldsConfig`、`BasicAirframeConfig`、`ControlSurfacesConfig`、`DynamicDerivativesConfig`、`AeroForceMomentConfig`、`SensorSingleConfig` | 尺度、构型、表格与分系统参数 |
| 初值 | `build_initial_state`、`build_ground_initial_state` | 平飞默认状态与跑道坐标系下的滑行、接地状态 |
| 维度 | `XDIM`、`UDIM`、`DDIM`、`NDIM`、`YDIM` | 状态、输入、扰动、噪声与观测维度常量 |
| 手柄与 Proto | `StickAxes`、`merge_active_sidestick_axes`、`airdata_angles_to_proto_radians` | 手柄轴合并与气流角单位投影 |

逐条签名与示例见[API 参考](../../api/gtm/index.md)，块级参考见[块 API](../../api/gtm/blocks/index.md)。

系统导出的量分两类。状态与推导量包括 `pos_ned`、`vel_body`、`vel_ned`、`quat`、`omega_body`、`euler`、`gamma`、`altitude`、`alpha`、`beta`、`V`、`VE`、`mach`、`qbar`、`nz`；力与力矩包括 `force_aero`、`force_engine`、`force_gravity`、`moment_aero`、`moment_engine`，以及 `coefficients`、`reynolds`、`uvw`、`wind_omega`。开启地面接触后额外导出 `ground_force_body`、`ground_moment_body`、`ground_penetrations`、`ground_normal_forces`、`ground_longitudinal_forces`、`ground_lateral_forces`、`ground_contact_count`。

## 扩展点

路径相对 `models/fr_gtm/`。

| 改动目标与源码位置 | 首先验证 |
| --- | --- |
| **气动表与系数插值**：`src/fr_gtm/blocks/aero.py`、`src/fr_gtm/data/aero_tables.npz` | `just test-one tests/test_reference.py` |
| **配置派生与尺度、构型**：`src/fr_gtm/config.py` | `just test-one tests/test_config.py` |
| **系统接线与导出量**：`src/fr_gtm/system.py` | `just test-one tests/test_system.py` |
| **质量与不确定度**：`src/fr_gtm/blocks/mass.py` | `just test-one tests/test_reference.py` |
| **发动机模型**：`src/fr_gtm/blocks/engine.py` | `just example-backends` |
| **传感器与噪声通道**：`src/fr_gtm/blocks/sensor.py` | `just test-one tests/test_system.py` |
| **风、紊流与运行时参数**：`src/fr_gtm/blocks/wind.py` | `just test-one tests/test_system.py` |
| **手柄轴合并**：`src/fr_gtm/stick_input.py` | `just test-one tests/test_stick_input.py` |
| **Proto 气流角投影**：`src/fr_gtm/proto_projection.py` | `just test-one tests/test_proto_projection.py` |
| **跨后端数值一致**：`src/fr_gtm/system.py`、`blocks/` 下的表达式 | `just test-one tests/test_backends.py` |

改表格方向、状态顺序或参数布局时，同步更新 `tests/data/` 下的冻结参考，并重新跑跨后端回归。

## 验证

| 命令 | 覆盖范围 |
| --- | --- |
| `just test` | `tests/` 下的全部回归 |
| `just test-one <path>` | 单个测试文件，例如 `just test-one tests/test_reference.py` |
| `just example-inspect` | 模型可编译，布局与缓存状态可达 |
| `just example-simulate` | 短仿真可运行并落盘 |
| `just example-disturbances` | 风、紊流、不确定度与噪声参数可注入 |
| `just example-backends` | NumPy、CasADi 与可选 JAX 的一次求值一致 |
| `just example-trim` | CasADi 后端下的配平与线性化 |
| `just example-ground takeoff`、`just example-ground touchdown` | 起落架地面接触的滑行与接地 |
| `just test-examples` | 离线示例的串联 smoke |
| `just test-examples-stick` | 两个手柄脚本的 dry-run |
| `just benchmark-jax-compile` | JAX 跟踪、lower 与编译耗时，结果写入 `build/` |
| `just check` | 该目录的 lint、格式与类型门 |
| `just pre-commit` | 提交前的完整门禁 |

冻结参考是数值行为的基线：`tests/data/gtm_reference.npz` 由 `scripts/generate_reference.py` 从外部 `gtm_ad` 生成，覆盖两套尺度、四种构型与风、不确定度、传感器三个额外用例，常规测试只读该文件，不依赖外部 checkout。跨后端的逐步轨迹基线是 `tests/data/gtm_backend_trajectory.npz`，由 `tests/generate_gtm_backend_reference.py` 生成。气动表形状、惯性张量与配置拒绝逻辑在 `tests/test_config.py`。

## 相关页面

- [gtm 组件](../../guide/components/gtm.md)：安装、使用范式与排障
- [API 参考](../../api/gtm/index.md)：公开签名与示例
- [开发者手册](../index.md)：分层与验证入口
