# 验证与扩展

`fr_evtol` 的回归面很窄：六个 pytest 用例、没有冻结轨迹、没有可运行示例。这一章给出每个用例覆盖什么、命令怎么跑，以及扩展时要同时改哪些地方。

## 测试覆盖

| 文件 | 用例 | 覆盖 |
| --- | --- | --- |
| `models/fr_evtol/tests/test_system.py` | `test_system_compiles_with_every_block_input_connected` | 编译通过、`model.u.keys == ["Root::force_body", "Root::moment_body", "Root::u"]`、`n_x == 17`；缺来源时编译报 `unconnected_block_input` |
| `models/fr_evtol/tests/test_system.py` | `test_system_runs_steps_with_actuator_and_body_loads` | `dt=0.01` 推进五步：状态有限、四元数范数为 1（`atol=1e-12`）、`pos_ned[2] < 0`、`vel_body[2] < 0`、`0 < control_actual[0] <= command[0]` |
| `models/fr_evtol/tests/test_config.py` | `test_default_config_has_consistent_inertia_and_control_limits` | `RPMMax is None`、`inertia @ inertia_inv ≈ I`、限幅长度均为 4 |
| `models/fr_evtol/tests/test_config.py` | `test_rpm_max_can_be_set_when_propulsion_data_is_available` | `RPMMax=2400.0` 可设置 |
| `models/fr_evtol/tests/test_config.py` | `test_default_thrust_limits_are_scaled_to_the_evtol_plant` | `thrust_cmd_limit_top == sum(Tmax)`、`thrust_cmd_limit_bottom == sum(Tmin)`、`thrust_rate_limit == 2 * sum(Tmax)`、推重比落在 1.5 与 3.0 之间 |
| `models/fr_evtol/tests/test_config.py` | `test_default_initial_condition_is_ground_hover` | 位置与机体系速度为零、`control[0] == mass * 9.8` |

推进用例里的载荷是人为约定的：`force_body = [0, 0, -mass * 9.8]` 是单位初始姿态下的净向上力。用例检查状态有限、四元数单位长度，以及 NED 位置和机体速度的第三分量为负。改动力学时必须同时改这条期望。

没有冻结参考数据：包内没有 `tests/data/` 目录，也没有跨后端轨迹对比。`eVTOLActuator` 同样没有独立用例，它的限幅与初始位置只通过上述推进用例间接验证。

## 命令

全部在 `models/fr_evtol/` 下执行：

| 命令 | 覆盖范围 |
| --- | --- |
| `just test` | `tests/` 下全部用例 |
| `just test-one tests/test_config.py` | 单个文件或单个用例，改动配置字段后的窄验证 |
| `just check-lint` | 对 `src/`、`tests/`、`examples/` 执行 ruff check 与格式检查 |
| `just check-types` | 对 `src/`、`tests/` 执行 mypy |
| `just check` | `check-lint` 与 `check-types` 的组合 |
| `just build` | 用 uv 构建 `fr_evtol` 分发包 |
| `just pre-commit` | 依次执行 `check`、`test`、`build` |
| `just setup-stick` | 引入 fly-stick 与 proto 绑定，仅用于手柄联调，不是测试前置 |

快速自检也可以直接跑一段脚本，确认编译规模没变：

```bash
cd models/fr_evtol
uv run python -c "
from fly_ruler_core import compiler, runtime, ModelSettings, targets
from fr_evtol.config import eVTOLConfig
from fr_evtol.system import eVTOLSystem
program = compiler.prepare(
    eVTOLSystem.build('Root', eVTOLConfig.default()),
    settings=ModelSettings(integrator='rk4', dt=0.01),
)
m = runtime.bind(compiler.compile(program, target=targets.numpy))
print(m.n_x, m.n_u, m.n_p, m.n_y, m.n_xd)
"
```

期望输出 `17 10 19 27 0`。

## 扩展点

| 改动目标与源码位置 | 首先验证 |
| --- | --- |
| 把执行机构输出映射成刚体载荷：`models/fr_evtol/src/fr_evtol/system.py` 中 `actuator.position_out` 到 `eom.force_body`、`eom.moment_body` 的连接 | 去掉两个力/力矩根输入后仍能编译，`model.u.keys` 断言同步更新，并补一条数值回归 |
| 接入推进与气动力块：`models/fr_evtol/src/fr_evtol/system.py` 的装配与 `models/fr_evtol/src/fr_evtol/blocks/` 的新块 | 编译成功，且刚体输入端口有来自块的连接（多个来源先求和） |
| 新增块并导出：`models/fr_evtol/src/fr_evtol/blocks/` 与同目录 `__init__.py` | `just check-lint`、`just check-types`，再跑 `just test` |
| 修改旋翼数量或推进常量：`models/fr_evtol/src/fr_evtol/config.py` 的 `eVTOLPlantConstants` | `just test-one tests/test_config.py` 中惯量自洽、限幅长度与推力标定断言 |
| 调整控制限幅与增益：`models/fr_evtol/src/fr_evtol/config.py` 的 `eVTOLControlLimits` | `just test-one tests/test_config.py`，并确认执行机构初始位置仍取 `thrust_cmd_limit_bottom` |
| 增加示例流程：`models/fr_evtol/examples/` 与 `models/fr_evtol/justfile` 的新 recipe | 新 recipe 从 `eVTOLConfig.default()` 走到编译并至少推进若干步 |

改动同时要同步文档：开发侧是本章与[块方程与配置](/dev/components/evtol/02-blocks-config)，用户侧是[组装与编译](/guide/components/evtol/01-build)、[初值、输入与参数](/guide/components/evtol/02-state-input)与[能力边界与扩展](/guide/components/evtol/04-boundaries)，接口签名变化还要在 `docs/.vitepress/config.mts` 的 evtol 侧边栏下登记新页面。

## 已知缺口

| 缺口 | 影响 |
| --- | --- |
| 没有推进与气动力块 | 无法做端到端飞行数值回归，只能验证骨架可编译、可推进 |
| 没有冻结参考数据 | 改动力学方程时没有跨后端一致性的守门数据 |
| 没有可运行示例 | 用户侧只能照文档手写载荷，`justfile` 没有 `example-*` recipe |
| 舵面限幅与增益沿用 F16 | 数值不可信，改动前需要本机的气动数据 |
| 惯量无正定校验 | 加载真实机型数据时非法惯量要等到运行期才暴露 |

## 相关页面

- [装配与语义边界](/dev/components/evtol/01-architecture)：接线与不变量
- [块方程与配置](/dev/components/evtol/02-blocks-config)：配置字段语义
- [evtol：可编译的 eVTOL 骨架](/guide/components/evtol)：用户手册
- [std 实现](/dev/components/std/03-runtime)：记录与运行期设施的接口
