# 验证与扩展

GTM 的回归分三层：结构回归看路径与维度，数值回归看与外部 `gtm_ad` 冻结参考的偏差，跨后端回归看四个后端在整条轨迹上的漂移。这一章给出改动到命令的映射，以及扩展时的落点。

## 扩展点

| 改什么 | 主要影响 | 先跑什么 |
| --- | --- | --- |
| `blocks/aero.py` 与 `data/aero_tables.npz` | 系数与载荷，配平点可能移动 | `just test-one tests/test_reference.py`，再 `just example-trim` |
| `config.py` 的字段与默认值 | 配置派生、TOML 覆盖、缩放与构型 | `just test-one tests/test_config.py` |
| `system.py` 的块接线与 `fr.export` | 完整路径、观测布局、状态维数 | `just test-one tests/test_system.py` |
| `blocks/mass.py` | 重量与惯量，配平与动导都不变但力矩尺度变 | `just test-one tests/test_reference.py` |
| `blocks/engine.py` 与 `config.py` 的两种发动机滞后配置 | 默认一阶/可选二阶油门滞后、推力与发动机力矩 | `just test-one tests/test_engine_first_order.py`、`just test-one tests/test_engine_lag.py`、`just test-one tests/test_reference.py` 与 `just example-backends` |
| `blocks/sensor.py` | 17 通道反馈与噪声通道映射 | `just test-one tests/test_system.py` |
| `blocks/wind.py` | 风、切变与 Dryden 门控 | `just test-one tests/test_reference.py`、`tests/test_backends.py` |
| `stick_input.py` | 手柄轴归一化与可视化机型 | `just test-one tests/test_stick_input.py` |
| `proto_projection.py` | 气流角单位投影 | `just test-one tests/test_proto_projection.py` |
| 跨后端数值 | 四个后端一致性 | `just test-one tests/test_backends.py` |

改动后按 `just check-types`、`just check-lint`、`just check` 的顺序自查，再跑 `just pre-commit` 走完整门禁。

## 冻结参考

| 文件 | 生成方式 | 覆盖范围 |
| --- | --- | --- |
| `tests/data/gtm_reference.npz` | `scripts/generate_reference.py`，从外部 `gtm_ad` 导出 | 两套尺度与四种构型，另加风、不确定度与传感器三个额外用例 |
| `tests/data/gtm_backend_trajectory.npz` | `tests/generate_gtm_backend_reference.py` | 逐步轨迹基线，用于跨后端漂移比较 |

冻结参考可以重新生成，但重生成意味着接受新的数值基线：先确认改动是有意为之，再在提交说明里写清是表格、配置还是方程的差异。

两份参考都把油门建成一阶作动器状态，原二阶模型用例显式选择 `EngineLagConfig`，因此 `tests/test_reference.py` 逐通道比对时跳过参考布局里的油门导数槽，改用配平反解得到的解析式核对；`tests/test_backends.py` 的轨迹用例油门指令恒为 40%，默认一阶滞后停在配平状态，整条轨迹仍与参考一致。新增的 `tests/test_engine_lag.py` 承担该通道自身的解析回归。

## 回归覆盖

| 测试 | 覆盖内容 |
| --- | --- |
| `tests/test_config.py` | `Mode` 四种构型乘两套尺度都能装载，TOML 稀疏覆盖与非法输入 |
| `tests/test_system.py` | 状态、输入、输出路径与维度，`PyCompiler` 产物的结构一致性 |
| `tests/test_reference.py` | 与冻结参考的数值对比，油门导数槽按解析式单独核对 |
| `tests/test_engine_first_order.py` | 默认配置、TOML 模型切换、一阶解析响应与五后端一致性 |
| `tests/test_engine_lag.py` | 二阶油门滞后的解析阶跃响应、配平初始化、指令钳位与时间尺度缩放 |
| `tests/test_backends.py` | NumPy、CasADi、JAX 与 native 在轨迹上的偏差 |
| `tests/test_stick_input.py` | 手柄可视化机型选择 |
| `tests/test_proto_projection.py` | 气流角由度投影到弧度 |

示例脚本承担端到端检查：`just test-examples` 串联六个离线脚本，`just test-examples-stick` 跑手柄 dry-run，`just example-ground takeoff` 与 `just example-ground touchdown` 覆盖地面场景。

## 与 std、core 的边界

- std 的作动器、六自由度、大气、风与地面接触块有自己的回归，模型侧只验证接线与参数传递，不去重复 std 的数值断言。
- core 的编译、后端与产物门禁由内核仓库负责，GTM 侧验证的是路径、维度与数值差异。
- 配平与线性化只支持 CasADi 模型，NumPy 或 JAX 上调用会直接报错，这属于设计约束而非缺陷。

## 相关页面

- [装配与语义边界](/dev/components/gtm/01-architecture)：配置与接线
- [块方程与气动数据](/dev/components/gtm/02-aero-data)：方程与数据契约
- [gtm 组件](/guide/components/gtm/06-troubleshooting)：面向使用的排障
