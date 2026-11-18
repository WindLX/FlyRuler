# 验证与扩展

改一块之前先知道哪条回归会拦住你。这一章给出扩展点、冻结参考的用法与回归覆盖表。

## 扩展点

| 想做的事 | 要动的地方 | 先跑什么 |
| --- | --- | --- |
| 新增一张气动表 | `resources.py` 的轴常量与 `_interp` 调用点，必要时补齐 `data/` 下的 `.dat` | `just test`（系数与冻结轨迹会立刻反映出差异） |
| 换大气口径 | `components/airdata.py` 与 `atmosphere_si` 的分派，同时覆盖 `pyf16` 与 `atmos76` | `just test`，两个口径都有对应断言 |
| 改传感器通道 | `components/sensor.py` 的 `clean` 顺序、`Y_DIM`、`F16SensorNoiseConfig.flat_std()` 与 `Root::n` 维度 | `just test`，噪声通道顺序错位会被 `test_sensor_noise_changes_measurement_only` 抓到 |
| 加状态 | 块的声明与 `build_initial_state`，以及需要约束它的配平规格 | `just example-inspect` 看新维度，再 `just test` |
| 加运行时参数 | 块内的 `fr.param`，并在文档中登记路径与单位 | `just example-inspect` 与 `just test` |
| 加地面场景 | `ground_operations.py` 的场景分支与 `build_ground_initial_state` 的参数 | `just example-ground`，四后端都跑一次 |
| 换参考场景 | `tests/generate_pyf16_backend_reference.py` 的初值、步长与采样步 | 重生成 `.npz`，再跑 `just test` |

## 冻结参考

跨后端回归不导入外部 pyf16，读数来自冻结文件：

```python
BACKEND_REFERENCE = np.load(
    Path(__file__).parent / "data" / "pyf16_backend_trajectory.npz"
)
TRAJECTORY_BACKENDS = ("numpy", "casadi", "native", "jax")
```

`tests/data/pyf16_backend_trajectory.npz` 由 `tests/generate_pyf16_backend_reference.py` 生成：

```bash
uv run python tests/generate_pyf16_backend_reference.py
```

生成脚本的默认场景是 `dt=0.01`、`SAMPLE_STEPS=[0, 1, 2, 3]`、12 元 pyf16 初值（N/E 位置与 10000 ft 高度、零欧拉角、500 ft/s、零气流角与角速度）与 `COMMAND=[1000, 0, 0, 0]`。参考检出不在默认同级路径时用环境变量指定：

```bash
PYF16_PATH=/path/to/pyf16 uv run python tests/generate_pyf16_backend_reference.py
```

比较容差是绝对容差加相对项（`state_atol + 1e-5 * |reference|`），因此轨迹量级变大时容差跟着放宽。

## 回归覆盖

| 文件 | 覆盖 |
| --- | --- |
| `tests/test_system.py` | NumPy 编译、系统级操纵效能查询穿透到植物、配置拒绝非法惯量与噪声形状、初值布局、连续输出有限性、初始气动与系数对齐 pyf16、`atmos76` 口径、非零四元数的欧拉角输出、单步推进、噪声只改观测、风与 Dryden 用相对气流、运行时不确定度只改所属量、地面布局与静支撑、接地短轨迹有限性 |
| `tests/test_backends.py` | 四个后端的地面一步一致；四个后端的轨迹对齐冻结参考；零空速下的气流角雅可比有限 |
| `tests/test_fly_stick_example.py` | 手柄投影到 F-16 视觉与新的姿态契约 |

命令在 `models/fr_f16/` 下执行：

| 命令                   | 位置       | 内容                   |
| ---------------------- | ---------- | ---------------------- |
| `just check`           | `justfile` | 静态检查与类型检查     |
| `just test`            | `justfile` | 单元测试与冻结参考回归 |
| `just example-inspect` | `justfile` | 维数与变量清单         |
| `just pre-commit`      | `justfile` | 检查、测试与全部示例   |

`tests/test_reference.py` 另读 `tests/data/pre_refactor_trajectory.npz`：分别使用 pyf16、atmos76 与三轮接地工况，施加非零风、Dryden、测量噪声、非对称舵面和质量/载荷扰动，比较四后端的状态、导数、clean_y/y 和物理诊断。它约束结构迁移保持既有行为，不替代 pyf16 外部来源与独立物理判据；数据条件见同目录 README，常规测试不重新生成。

`tests/test_model_tools.py` 覆盖独立与嵌套实例、独立 I/O 根、父状态默认值、JAX jit/vmap/梯度、CasADi SX/MX、产物搬迁恢复、真实 Graph HTTP 和记录端点。`tests/test_config_resources.py` 检查配置冻结、局部校验、一次性几何注入、轴顺序与列主序张量。

安装验收先 `just build`，将 wheel 与 SDK 安装到独立虚拟环境，再从源码目录外用该环境 Python 运行 `scripts/check_install.py` 的绝对路径；验收同时读取安装包内 HIFI 表并运行短轨迹。

## 边界

- 冻结轨迹是数值契约：改气动表、状态布局、传感器通道或积分设置后，先看差异是否来自预期改动，再决定是否重生成参考。
- 冻结文件自包含，常规测试不需要 pyf16 检出；只有重生成参考时才需要。
- JAX 后端在轨迹回归中按参数化参与，未安装依赖时会跳过，因此跨后端一致性以能跑起来的后端为准。
- 气动表的轴顺序与单位是数据契约：`order="F"`、轴用度、几何量用 SI 在块内换算，改动必须带数值回归。

## 相关页面

- [装配与语义边界](/dev/components/f16/01-architecture)：改动会波及的接线
- [气动数据与块方程](/dev/components/f16/02-aero-data)：表格与系数合成
- [f16 组件](/guide/components/f16)：面向使用者的验证入口
