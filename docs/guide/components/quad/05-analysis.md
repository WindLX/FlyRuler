# 配平、线性化与后端对比

同一个模型声明可以降到不同后端上执行，也可以被配平与线性化工具直接调用。这一章给出电机稳态的部分配平流程、线性化结果的形状与含义、三个后端的一致性对比，以及用来核对产物的检查手段。

对应示例：`models/fr_quad/examples/trim_linearize.py`、`models/fr_quad/examples/backend_compare.py`、`models/fr_quad/examples/inspect_model.py`。

## 电机部分配平

配平与线性化要求 CasADi 后端。先把指令算到一个接近悬停的初值：单个旋翼的目标推力是 `mg/4`，用 `rpm_to_thrust` 表反查转速，再用 `pwm_to_rpm` 表反查 PWM，最后仿射回归一化指令：

<<< @/../models/fr_quad/examples/trim_linearize.py#05-analysis-1

初值、约束与求解选项都写在 `TrimSpec` 里；被配平的导数约束用完整路径给出（这里只要求四个转子转速的导数为零）：

<<< @/../models/fr_quad/examples/trim_linearize.py#05-analysis-2

`solve()` 返回的 `TrimResult` 给出 `success`、`stats`、`x_opt`、`u_opt` 与 `x_dot_opt`，用 `model.x.read(..., by="path")`、`model.u.read(..., by="path")` 读回路径化的结果：

```python
x_by_path = model.x.read(trim.x_opt, by="path")
u_by_path = model.u.read(trim.u_opt, by="path")
motor_xdot = model.xdot.read(trim.x_dot_opt, by="path")["Root.rotor::motor_rpms"]
```

`model.xdot` 给出的是状态导数空间，因此 `motor_xdot` 就是转速导数；电机部分配平成功的直接判据是它的最大绝对值接近零。这里固定了刚体状态，没有约束全部刚体加速度，因此所得解不等同于整机悬停平衡点。

## 线性化

把配平解当作工作点，选择要保留的状态、输入与输出，就能得到线性模型：

<<< @/../models/fr_quad/examples/trim_linearize.py#05-analysis-3

`LinearizationResult` 给出 `A`、`B`、`C`、`D` 四个矩阵，以及 `x_op`、`u_op`、`y_op`、`x_dot_op` 与 `dimensions`。`x_keys`、`u_keys`、`y_keys` 是可选的子集：不写就取全部通道，写上就只保留指定的完整路径。滚转、俯仰、偏航回路通常只关心 `Root.rb::vel_body`、`Root.rb::omega_body`、`Root.rotor::motor_rpms` 与 `Root::motor_cmds`。

## 后端对比

三个后端共享同一份声明，目标生成、绑定与首次求值耗时，以及一次求值的数值可以逐项对比：

<<< @/../models/fr_quad/examples/backend_compare.py#05-analysis-1

以 NumPy 的结果为参考，打印每个后端的生成、绑定与首次求值耗时，以及 `xdot`、`y` 的最大偏差。JAX 未安装时脚本会跳过它；启用 JAX 时，此比较脚本显式配置 CPU x64，以符合其参考精度要求。普通 JAX 仿真默认使用 float32，FlyRuler 不会自动切换到 x64。

## 产物与 Graph

`inspect_model.py` 先 prepare，再用 `fr.artifacts.save(program, output_dir=...)` 保存与后端无关的 ModelProgram，打印布局并打开 Graph；`just example-inspect --no-graph` 只打印与保存，不启动服务器：

<<< @/../models/fr_quad/examples/inspect_model.py#05-analysis-1

默认独立模型的维度为 `n_x=17`、`n_xdot=16`、`n_xd=0`、`n_u=26`、`n_p=20`、`n_y=38`。四元数存储占 4 维，姿态切空间占 3 维，不能用状态长度猜导数长度。

默认产物在 Graph 服务退出后随临时目录清理；`--output /path/to/quad-program` 可指定保留目录，其 `model` 子目录已存在时拒绝覆盖。搬迁整个目录后，用 `fr.artifacts.read_program(path)` 恢复，再 `fr.compiler.compile(program, target=...)`、`fr.runtime.bind(...)` 选择后端执行。资源表随产物保存，不依赖源配置文件位置，细节见[编译产物](/api/core/artifacts/index)。

## 边界与坑

| 现象 | 原因 |
| --- | --- |
| 配平跑不起来 | `TrimSolver` 与 `LinearizationSolver` 需要 CasADi 后端编译出的模型 |
| 配平不收敛 | 初值离解太远；用标定表反查悬停转速，并把 `motor_rpms` 的导数约束与初值放在同一量级 |
| A、B 形状与预期不符 | `x_keys`、`u_keys` 没写就是全通道；本模型的状态含四元数，姿态通道会展开 |
| JAX 与 NumPy 偏差超出预期 | JAX 默认使用 float32；初值、输入或 `dt` 不一致也会改变结果。先统一比较条件；严格参考需要 float64 时，在首次导入前显式配置 CPU x64 |
| 改了标定表后旧产物还在用 | 保存的 ModelProgram 是准备时的快照；用新配置重新 prepare 并生成新产物 |
| 电机配平成功但仿真仍然漂移 | 示例只约束电机导数；整机悬停还需使刚体加速度与角加速度满足平衡条件 |

## 这一章用到的 API

- [quad 配置](/api/quad/config)：标定表字段与不确定度上界
- [std 配平](/api/std/runtime/trim/index)：`TrimSolver`、`TrimSpec`、`TrimResult`
- [std 线性化](/api/std/runtime/linearize/index)：`LinearizationSolver`、`LinearizationSpec`、`LinearizationResult`
- [core 编译产物](/api/core/artifacts/index)：`save`、`read_program`
- [core 后端与目标](/api/core/targets)：`targets.numpy`、`targets.casadi`、`targets.jax`
