# 装配与语义边界

`models/fr_gtm/src/fr_gtm/system.py` 是唯一的装配点，`config.py` 是唯一的配置派生点。这一章讲清这两层的实现与不能打破的约定。

## 配置派生

`GTMConfig` 是 pydantic 模型树，聚合 `AircraftConfig`、`WindConfig`、`UncertaintyConfig`、`EngineConfig`、`ActuatorConfig`、`AeroConfig`、`SensorConfig` 与可选的 `GroundContactConfig`。`default(is_fullscale, mode)` 是唯一的派生入口：缩比因子是 `1/0.055`，四套 flap/gear 构型各自选一套气动增量，切换尺度或构型必须重新调用 `default`。

`from_toml(path)` 以 `default` 为基线做稀疏覆盖，`aircraft` 段变化会重新派生发动机、不确定度与气动表配置；`aero.data_path` 的相对路径按 TOML 文件所在目录解析；文件里若还有早已移除的 `trim_model_type` 键会抛 `ValueError`。气动表来自包内资源 `models/fr_gtm/src/fr_gtm/data/aero_tables.npz`，表字段是 `Field(exclude=True)` 缓存，序列化只保留资源引用。

## 七个块与接线

`GTMSystem` 创建 `actuator`、`wind`、`mass`、`aero`、`engine`、`eom`、`sensor` 七个块，`cfg.ground.enabled` 为真时再挂 `ground`：

| 块 | 来源 | 关键接线 |
| --- | --- | --- |
| `actuator` | std `SimpleActuator`（`adim=4`，`expose_params=False`） | `Root::u >> actuator.command` |
| `wind` | 模型侧 `Wind` 子系统 | 高度接 `-eom.pos_ned_out[2]`，机体系速度与 `DCM` 从刚体来，白噪声从 `Root::d` 来 |
| `mass` | 模型侧 `Mass` | 输出 `mass`、`inertia`、`inertia_inv` 直接喂给刚体 |
| `aero` | 模型侧 `Aero` | 消费作动器位置、位置、机体系速度、四元数、角速度与风 |
| `engine` | 模型侧 `Engine` | 消费作动器位置、角速度、压力比与动压 |
| `eom` | std `RigidBody6DOFQuaternion`（`enable_external_mass=True`） | 接收合力与合力矩，输出运动学量 |
| `sensor` | 模型侧 `Sensor` | 汇总 17 个物理反馈量，噪声取 `Root::n` 的前 17 路 |
| `ground` | std `GroundContact` | 消费位置、机体系速度、`DCM` 与角速度，输出力与力矩 |

合力按是否开地面分两条路径，含地面时是气动力、发动机推力、地面力与旋转后的重力之和；合力矩只含气动力、发动机力矩与地面力矩。`nz` 用非重力合力除以标称重量，符号取 FRD 下向上为正。观测在系统层拼装：`sensor.feedback` 前接四个指令通道得到 `Root::y`，`clean_feedback` 同样前接指令得到 `Root::clean_y`；`feedback_y` 与 `clean_feedback_y` 保持 17 维，刻意不含指令遥测，便于把控制器嵌在模型外面。

## 关键数据结构

| 结构 | 位置 | 说明 |
| --- | --- | --- |
| `GTMConfig` | `models/fr_gtm/src/fr_gtm/config.py` | 尺度、构型与全部嵌套配置 |
| `Mode` | 同上 | 襟翼与起落架的四个气动构型 |
| 维度常量 | `models/fr_gtm/src/fr_gtm/constants.py` | `XDIM=25`、`UDIM=4`、`DDIM=4`、`NDIM=21`、`PDIM=33`、`YDIM=21`、`FEEDBACK_YDIM=17` |
| 气动表资源 | `models/fr_gtm/src/fr_gtm/data/aero_tables.npz` | 基本系数、雷诺数、构型增量与操纵导数表 |
| 运行时参数 | 块声明 | 11 个路径、33 个数值，运行时可变、免重编译 |

## 语义边界

- **坐标与姿态约定固定**：导航系 NED、机体系 FRD、四元数 scalar-first，高度是 `-pos_ned[2]`。
- **角度内外有别**：对外接口用度，块内计算用弧度；风参数公开单位是弧度，冻结参考数据里存的是度。
- **随机量都是外部输入**：Dryden 噪声、传感器噪声与参数不确定度分别从 `d`、`n`、`p` 进入，全零输入下模型确定。
- **遥测不进入反馈**：`feedback_y` 只含 17 个物理量，四个作动器指令遥测被排除。
- **气动资源集中校验**：配置构造时读取 NPZ 并校验全部表轴与形状；气动块按语义资源组声明所需插值器，方向与单位转换在块内完成，顶层系统不做补正。
- **模型特有逻辑留在模型侧**：std 提供作动器、大气、风与刚体方程，GTM 特有的表格与符号处理不上升为通用能力。

## 改这一层的连带影响

改动块名或 `fr.export` 的名字会改变完整路径，`model.x.keys`、`model.y.keys`、记录列名与示例脚本里的路径字典都要同步。改合力或力矩的拼装会移动配平点与冻结参考，需要重新生成参考并重跑跨后端回归。改状态布局会同时影响 `XDIM`、`build_initial_state`、`build_ground_initial_state` 与 `TrimSpec` 里的路径。

## 怎么验证

- `just test-one tests/test_system.py`：接线与导出量的结构回归。
- `just test-one tests/test_config.py`：配置派生、TOML 覆盖与非法输入。
- `just test-one tests/test_reference.py`：与外部 `gtm_ad` 冻结参考的数值对比。
- `just example-inspect`：打印产物与完整路径清单，确认新增导出进入 `y.keys`。

## 相关页面

- [块方程与气动数据](/dev/components/gtm/02-aero-data)：五个块文件的实现
- [验证与扩展](/dev/components/gtm/03-verification)：命令与扩展点
- [std 实现](/dev/components/std/01-architecture)：被复用的作动器与刚体块
