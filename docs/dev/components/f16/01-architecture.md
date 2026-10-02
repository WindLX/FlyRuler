# 装配与语义边界

`fr_f16` 的根系统把配置、八个块与一组导出端口接成一张数据流图。这一章说明配置怎么组织、块之间接什么、哪些约定一旦改动就会波及全项目。

## 这一层做什么

`F16System.build("Root", cfg)` 是 `@fr.system` 装饰的装配函数：它创建三个根输入、实例化各块、把块端口连起来，再用 `fr.export` 把输出提升成带完整路径的观测端口。装配层只做接线与单位换算决策，具体方程留在各块里。

```python
cfg = F16Config.default()
builder = F16System.build("Root", cfg)
```

`build` 的第一个位置参数是顶层实例名，它决定所有完整路径的根；要把它嵌进另一个 `@fr.system`，用 `F16System("Root", cfg)` 形式实例化子系统。

## 配置怎么组织

`F16Config` 是八个字段的聚合，每个字段对应一处可调范围：

| 字段 | 类型 | 内容 |
| --- | --- | --- |
| `constants` | `F16PlantConstants` | 质量、惯量、翼展、参考面积、平均气动弦与重心位置 |
| `limits` | `F16ControlLimits` | 推力上下限与速率、三个舵面的偏度上下限与速率 |
| `initial` | `F16InitialCondition` | 默认位置、机体系速度、欧拉角、角速度与舵面 |
| `wind` | `F16WindConfig` | 跑道高度、稳态风、紊流强度与 Dryden 两个长度尺度 |
| `ground` | `GroundContactConfig` | 地面接触开关与三个接触点 |
| `uncertainty` | `F16UncertaintyConfig` | 相对扰动上界 `relative_limit` |
| `sensor_noise` | `F16SensorNoiseConfig` | 23 通道的一倍标准差 |
| `atmosphere` | `F16AtmosphereModel` | `"pyf16"` 或 `"atmos76"` |

`F16Config.default(*, enable_ground=False)` 返回自洽的默认组合，只改 `ground.enabled` 一个开关，其余派生量（静支撑载荷、`initial_lef` 的动压口径）都跟着这个开关与 `atmosphere` 走。配置没有 TOML 装载入口，要改哪一项就直接构造对应嵌套模型。

## 块与接线

| 块 | 输入 | 输出 | 接线要点 |
| --- | --- | --- | --- |
| `actuator`（std `SimpleActuator`） | `Root::u` | `position_out` | 四个通道带增益、速率与位置限幅，初始位置是最小推力与零舵偏 |
| `wind` | 高度、机体系速度、DCM、`Root::d` | `uvw`、`omega`、`steady`、`gust` | 稳态风经风切变修正后与 Dryden 输出相加，紊流由 `turbulence_level > 1e-3` 门控 |
| `aero` | 机体系速度与角速度、`wind.uvw`、`wind.omega`、高度、作动器位置、`d_lef` | 力、力矩、系数、大气量、气流角 | 块内先形成相对气流与速率，再按表查系数 |
| `lef`（前缘襟翼） | 高度、`aero.tas`、`aero.alpha` | `lef`、`lef_deg` | 自带状态与反馈回路，指令由迎角与动压反馈生成 |
| `propulsion` | `actuator.position_out[0:1]` | `force_body` | 推力只沿机体 x 轴，带相对扰动 |
| `mass` | 无 | `mass`、`inertia`、`inertia_inv` | 质量与惯量带相对扰动，镜像分量共享扰动 |
| `eom`（std `RigidBody6DOFQuaternion`） | 合力、合力矩、质量、惯量 | 位置、速度、四元数、角速度、DCM、欧拉角 | 允许外部质量输入，重力在装配层旋到机体系 |
| `sensor` | 位置、NED 速度、欧拉角、陀螺、比力、气流角、动压、作动器位置、`Root::n` | `clean_y`、`measurement` | 23 通道布局固定，噪声由外部样本乘标准差 |
| `ground`（可选） | 位置、机体系速度、DCM、角速度 | 力、力矩与各接触量 | 只在 `cfg.ground.enabled` 时接入 |

合力与合力矩在装配层拼装：

```python
gravity_ned = fr.math.vector([0.0, 0.0, mass.mass[0] * 9.80665])
gravity_body = eom.DCM.T @ gravity_ned
total_force = aero.force_body + propulsion.force_body + gravity_body
total_moment = aero.moment_body
specific_force_body = non_gravitational_force / mass.mass
```

开了地面则在合力、合力矩与非重力力里各加一项地面贡献。

## 关键数据结构与不变量

- **单位与坐标**：对外只用 SI、NED/FRD 与标量在前四元数。表格里的英尺、节、度与 R 在块内部换算，参考映射集中在 `model.py` 与 `aero_data.py`。
- **重力的位置**：重力沿 NED 正下方，必须先旋到机体系再与气动、推力、地面力相加。比力只含非重力项，因此加速度计读数不包含重力。
- **前缘襟翼的状态**：`Root.lef::lef`（rad）与 `Root.lef::feedback_state`（deg）是状态，不是输出；速率上限 25°/s，偏度在 0~25° 之间。
- **推力链路**：推力指令先经过作动器的增益与限幅，再进入推进块，因此 `control_actual` 与 `Root::u` 不是同一个量。
- **相对气流**：空速与气流角由 `vel_body - wind_uvw` 定义；Dryden 用机体系速度模长作为输入速度，避免气动与风之间形成代数环。
- **系数顺序**：对外公开的系数顺序沿用 pyf16 的 `[CX, CZ, Cm, CY, Cn, Cl]`，块内再映射到 FRD 的力与力矩。
- **输入契约**：`Root::u` 为 4 元、`Root::d` 为 4 元、`Root::n` 为 23 元；扰动样本由调用方提供，模型内部不生成随机数。

## 改这里的连带影响

- 改 `constants` 里的 `b`、`s`、`c_bar` 或质量惯量会让气动力矩与冻结参考同时移动；`x_cg`、`x_cg_r` 决定力矩参考点。
- 改块名或 `fr.export` 的名字会改变完整路径，`model.x.keys`、`model.y.keys`、记录列名、示例里的路径字典以及配平与线性化规格中的键都要同步。
- 改状态布局会同时影响状态维度、`build_initial_state`、`build_ground_initial_state` 与冻结轨迹参考。
- 改传感器通道顺序或标准差顺序会改变 23 通道布局与 `flat_std()` 的对应关系，冻结参考与示例里的噪声向量要一起更新。
- 改大气口径要同时覆盖 `pyf16` 与 `atmos76` 两套参考，`initial_lef` 的动压与静压必须同口径。

## 怎么验证

```bash
cd models/fr_f16
just check
just test
just example-inspect
```

`just test` 覆盖状态与参数布局、气动表插值、跨后端一致性与冻结轨迹；`just example-inspect` 用来确认改动后的路径与维度。逐项覆盖见[验证与扩展](/dev/components/f16/03-verification)。

## 相关页面

- [f16 实现](/dev/components/f16)：分层与章节导览
- [气动数据与块方程](/dev/components/f16/02-aero-data)：各块的具体方程
- [f16 配置参考](/api/f16/config)：字段与校验
