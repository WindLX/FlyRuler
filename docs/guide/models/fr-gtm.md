# fr_gtm

`fr_gtm` 是 FlyRuler 版 Generic Transport Model。模型公式、查表数据、执行机构、风场、不确定性和传感器行为以外部 `gtm_ad` 为数值参考；FlyRuler 侧实现强调拓扑清晰和标准 Block 复用。

## 结构

```text
u ──> actuator ─┬─> aero ─┬─> eom ─┬─> sensor ──> y
                │         │        │       ▲
                └─> engine┘        │       │
d ──> wind subsystem ──────────────┘       n
mass ──────────────────────────────> eom
```

| 模块 | 职责 |
| --- | --- |
| `actuator` | 4 个执行机构状态与位置输出 |
| `wind` | 复用 `WindShear`、`SteadyWind`、`DrydenTurbulence` 组成风场子系统 |
| `mass` | 质量、重量、惯量和惯量逆 |
| `aero` | 大气、空速、气动查表、Kalviste 速率分解、气动力和力矩 |
| `engine` | 双发推力、ram drag 和发动机相关力矩 |
| `eom` | 复用 `RigidBody6DOFQuaternion` 推进刚体状态 |
| `sensor` | 21 维测量、偏置、比例误差和噪声 |

## 顶层接口

| 向量      | 维度 | 说明                                   |
| --------- | ---- | -------------------------------------- |
| `x`       | 25   | 刚体 13 维、执行机构 4 维、Dryden 8 维 |
| `xdot`    | 24   | SO3 姿态使用 3 维切空间导数            |
| `u`       | 4    | 控制输入                               |
| `d`       | 4    | 风场 / Dryden 激励                     |
| `n`       | 21   | 传感器噪声                             |
| `p`       | 33   | 风场参数和模型不确定性                 |
| `y`       | 21   | 完整传感器输出                         |
| `clean_y` | 21   | 无噪声测量输出                         |

所有状态、参数和结果访问都使用完整路径，例如 `Root.eom::vel_body`、`Root.wind.params::wind_speed`。

## 示例与验证

```bash
cd models/fr_gtm
just check
just test
just example-inspect
just example-simulate
just example-disturbances
just example-trim
just example-backends
just setup-stick
just -- example-fly-stick --profile examples/fly_stick_profiles/t16000m.toml
```

`example-trim` 使用 std 的 `TrimSolver` / `LinearizationSolver`，并用完整变量路径指定工作点。`example-fly-stick` 默认使用 CasADi + native codegen，`--backend numpy --no-proto` 可用于调试 Python runtime。`tests/data/gtm_reference.npz` 保存从 `gtm_ad` 生成的冻结基准；常规测试不依赖外部 `gtm_ad` 路径，只有明确更新基准时才运行 `tests/generate_gtm_backend_reference.py`。

## 相关页面

- [Wind](/guide/blocks/wind/)
- [RigidBody6DOFQuaternion](/guide/blocks/physics/rigid-body-6dof)
- [Graph 工具](/guide/graph)
