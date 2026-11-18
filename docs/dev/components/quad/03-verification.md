# 验证与扩展

这一章给出改动这块模型时的验证顺序与扩展点：先跑最窄用例，再跑配平示例，最后跑完整门禁。

## 扩展点

路径从仓库根写全，验证命令在 `models/fr_quad/` 目录下执行：

| 改动目标与源码位置 | 首先验证 |
| --- | --- |
| **系统装配、块连接与合力组装**：`models/fr_quad/src/fr_quad/system.py` | `just test-one tests/test_extended_model.py` |
| **标称参数、惯量校验与不确定度范围**：`models/fr_quad/src/fr_quad/components/` 对应局部配置 | `just test-one tests/test_config.py` |
| **标定表数值与坐标约定**：`models/fr_quad/config.toml` | `just test-one tests/test_config.py`、`just example-trim` |
| **推进动态与旋翼顺序、旋向**：`models/fr_quad/src/fr_quad/components/rotor.py` | `just test-one tests/test_rotor.py` |
| **质量与惯量的运行时缩放**：`models/fr_quad/src/fr_quad/components/mass.py` | `just test-one tests/test_extended_model.py` |
| **传感器通道顺序与标准差**：`models/fr_quad/src/fr_quad/components/sensor.py` | `just test-one tests/test_extended_model.py` |
| **风与地面接线**：`models/fr_quad/src/fr_quad/system.py`、`models/fr_quad/src/fr_quad/components/wind.py` | `just test-one tests/test_extended_model.py` |
| **示例脚本**：`models/fr_quad/examples/` | `just test-examples` |

改动标定表、质量或惯量会让既有配平、线性化与 native 产物失效，需要重跑对应的最窄用例与 `just example-trim`；改布局或旋翼顺序还要重跑跨后端对比。加一条新能力时，先确认它属于这架四旋翼而不属于通用块，再在 `components/` 里用 core 的声明 API 写方程，最后补一条独立于实现的数值判据。

## 验证命令

| 命令 | 覆盖范围 |
| --- | --- |
| `just check-lint` | 模型包源码、测试与示例的 lint 与格式 |
| `just check-types` | `src/`、`tests/`、`examples/`、`scripts/` 的类型检查 |
| `just check` | `check-lint` 与 `check-types` 依次执行 |
| `just test-one tests/test_quad.py` | 编译布局与维度、初值默认值、自由落体一步 |
| `just test-one tests/test_rotor.py` | 等转速零力矩、反扭矩符号与角速度平方关系、零速阻力雅可比 |
| `just test-one tests/test_extended_model.py` | 地面静态预载与摩擦、不确定度、外部风、传感器噪声、跨后端一致 |
| `just test-one tests/test_config.py` | `config.toml` 装载、局部配置、不可变性与非法输入报错 |
| `just test` | `tests/` 下全部 pytest 用例 |
| `just test-examples` | 六个示例脚本串行运行 |
| `just pre-commit` | `check` 与 `test` 组成的项目门 |

## 回归覆盖

跨后端回归在 `models/fr_quad/tests/test_extended_model.py` 里参数化对比 NumPy、CasADi、JAX 与 native，缺依赖或工具链时跳过；同一份用例还覆盖地面静态预载等于重量、摩擦与水平运动反向、倾斜接触产生恢复滚转力矩，以及关闭接触后与离地标称一致。

推进与气动的最窄判据在 `models/fr_quad/tests/test_rotor.py`：等转速零力矩、反扭矩随角速度平方、偏航符号按电机对给出。编译布局、初值默认值与自由落体一步在 `models/fr_quad/tests/test_quad.py`，配置装载与非法输入在 `models/fr_quad/tests/test_config.py`。

改标定表或推进模型后，先跑最窄用例，再跑 `just example-trim` 确认电机稳态部分配平仍能收敛，最后跑 `just pre-commit`。

短轨迹回归在 `tests/test_reference.py` 中使用 `tests/data/pre_refactor_trajectory.npz` 的冻结参考，对空中非对称指令、风、噪声与非零参数扰动，以及地面预载两类工况，比较四后端的状态、导数、反馈和诊断。这是行为保持证据；物理正确性另外由自由落体、支撑力、摩擦方向、一阶电机解析步进与单旋翼力矩判据约束。基线来源和采样条件见数据目录 README，不在常规测试中重新生成。

`tests/test_model_tools.py` 覆盖嵌套实例与独立 I/O 根、父状态默认值保留、JAX jit/vmap/梯度、CasADi SX/MX、产物目录搬迁、真实 Graph HTTP 请求和记录终点读取。

安装验收先 `just build`，把 wheel 与依赖安装到独立虚拟环境，再在源码目录外用该环境 Python 运行 `scripts/check_install.py` 的绝对路径。脚本确认 SDK 和模型来自该环境，并运行带风的无动力下落；不使用源码 TOML 或 editable 导入。

## 相关页面

- [装配与语义边界](/dev/components/quad/01-architecture)：改装配的连带影响
- [块方程与参数化](/dev/components/quad/02-blocks-config)：块与配置契约
- [quad 组件](/guide/components/quad)：使用者视角的用法与排障
