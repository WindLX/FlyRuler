# 能力边界与扩展

`fr_evtol` 现在是可编译、可推进的骨架，不是完整的飞行器模型。这一章说清楚已经有什么、还缺什么，以及往哪些文件里补。

## 已经落地

| 能力 | 位置 |
| --- | --- |
| 整机常量（质量、机翼几何、惯量与惯量逆、5 个旋翼的直径与推力上下限） | `models/fr_evtol/src/fr_evtol/config.py` |
| 四通道控制限幅、速率与增益 | `eVTOLControlLimits` |
| 初值（地面静止、单位姿态、悬停推力） | `eVTOLInitialCondition` |
| 四通道一阶执行机构，包住 std `SimpleActuator` | `models/fr_evtol/src/fr_evtol/blocks/actuator.py` |
| 六自由度刚体方程，复用 std `RigidBody6DOFQuaternion` | `models/fr_evtol/src/fr_evtol/system.py` |
| 状态、执行机构位置与欧拉角等 27 个输出量 | `eVTOLSystem` 的 `fr.export` |
| 装配与推进的回归测试 | `models/fr_evtol/tests/` |

## 还没有落地

| 能力 | 现状 |
| --- | --- |
| 推进与旋翼模型 | 没有；`Tmax`、`Tmin`、`CT`、`tau_eng`、`RPMMax` 等常量已在配置里，但没有块消费它们 |
| 旋翼控制分配 | 没有；`Root::u` 的推力通道只经过执行机构，不产生力 |
| 气动力 | 没有；`b`、`s`、`c`、`Cp`、`alpha0`、`M` 等气动常量同样没有被消费 |
| 重力块 | 没有；重力要由调用方写进 `Root::force_body` |
| 地面接触 | 没有；`GroundContact` 与 `GroundContactPoint` 在 std 中可用，模型侧未装配 |
| 风与大气扰动 | 没有；std 的 `WindShear`、`SteadyWind`、`DrydenTurbulence` 未接入 |
| 传感器与噪声 | 没有；输出是状态量的直接导出 |
| 配平与线性化 | 不可用；动力学右侧不自洽，先把载荷闭环补齐再谈 |
| 可运行示例脚本 | 没有；`examples/` 下只有手柄配置 `fly_stick_profiles/` |

配置里的 `D`、`Tmax`、`CT`、`RPMMax` 是给后续推进块预留的参数面，`RPMMax` 默认 `None`，表示推进数据可用时再显式设置。

## 怎么补一块进去

以接入重力与推力闭环为例，改动集中在三处：

1. 新增块模块，例如 `src/fr_evtol/blocks/propulsion.py`，用 `fr.BlockHandle` 返回 std 块或自定义块，并在 `src/fr_evtol/blocks/__init__.py` 的导出里加名字。
2. 在 `src/fr_evtol/system.py` 的 `eVTOLSystem` 里创建块、接线，把合力与合力矩接到 `eom.force_body` 与 `eom.moment_body`。多个载荷来源要先求和再接入。
3. 如果替换了根输入（例如把 `Root::force_body` 换成推力指令），同步更新 `tests/test_system.py` 里 `model.u.keys` 与 `model.n_x` 的断言，以及 `docs/dev/components/evtol/` 下的接口表。

模型包 AGENTS.md 里另有几条硬约束：

- 坐标系固定 NED/FRD，姿态是 scalar-first 四元数，复用 std 的刚体块。
- 所有信号使用完整 FlyRuler 路径（`Root.eom::...`、`Root::...`），不要用短名。
- 后端、向量布局或输入维度变化必须同步 `examples/`、测试与文档。
- 手柄或 Proto 的联调依赖只能通过 `just setup-stick` 显式引入，不能变成普通安装或测试的前置条件。

## 怎么验证

命令在 `models/fr_evtol/` 下执行：

| 命令 | 内容 |
| --- | --- |
| `just test` | `uv run pytest tests/ -v` |
| `just check` | `check-lint` 加 `check-types`：ruff 检查与格式、mypy 类型检查 |
| `just fmt` | 对 `src/`、`tests/`、`examples/` 运行 ruff 格式化 |
| `just pre-commit` | `check`、`test`、`build` 全跑一遍 |
| `just setup-stick` | 显式安装手柄闭环的可选依赖 |

当前测试覆盖：装配后每个块输入都有来源、`model.u.keys` 顺序、`n_x` 为 17、五步推进后状态有限且四元数保持单位长度、执行机构从零位跟随指令；配置侧覆盖惯量与惯量逆互逆、`RPMMax` 可设置、推力限幅与整机推力标定一致、初值为地面静止加悬停推力。

## 相关页面

- [组装与编译](/guide/components/evtol/01-build)：现有装配的细节
- [推进与记录](/guide/components/evtol/03-simulate)：当前怎么推进
- [evtol 实现](/dev/components/evtol)：分层、扩展点与验证
- [std 组件](/guide/components/std)：可直接复用的块与库
