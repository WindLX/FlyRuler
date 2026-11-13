# 配平、线性化与后端对比

同一个模型声明可以降到不同后端上执行，也可以被配平与线性化工具直接调用。这一章给出悬停配平的完整流程、线性化结果的形状与含义、三个后端的一致性对比，以及用来核对产物的检查手段。

对应示例：`models/fr_quad/examples/trim_linearize.py`、`models/fr_quad/examples/backend_compare.py`、`models/fr_quad/examples/inspect_model.py`。

## 悬停配平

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

`model.xdot` 给出的是状态导数空间，因此 `motor_xdot` 就是转速导数；配平成功的直接判据是它的最大绝对值接近零。

## 线性化

把配平解当作工作点，选择要保留的状态、输入与输出，就能得到线性模型：

<<< @/../models/fr_quad/examples/trim_linearize.py#05-analysis-3

`LinearizationResult` 给出 `A`、`B`、`C`、`D` 四个矩阵，以及 `x_op`、`u_op`、`y_op`、`x_dot_op` 与 `dimensions`。`x_keys`、`u_keys`、`y_keys` 是可选的子集：不写就取全部通道，写上就只保留指定的完整路径。滚转、俯仰、偏航回路通常只关心 `Root.rb::vel_body`、`Root.rb::omega_body`、`Root.rotor::motor_rpms` 与 `Root::motor_cmds`。

## 后端对比

三个后端共享同一份声明，编译耗时与一次求值的数值可以逐项对比：

<<< @/../models/fr_quad/examples/backend_compare.py#05-analysis-1

以 NumPy 的结果为参考，打印每个后端的编译耗时与 `xdot`、`y` 的最大偏差。JAX 未安装时脚本会跳过它；启用 JAX 时，此比较脚本显式配置 CPU x64，以符合其参考精度要求。普通 JAX 仿真默认使用 float32，FlyRuler 不会自动切换到 x64。

## 产物与缓存

给出 `OperationContext.store` 之后产物会落盘，`inspect_model.py` 把产物路径、缓存命中情况与各变量向量的完整路径清单打印出来：

<<< @/../models/fr_quad/examples/inspect_model.py#05-analysis-1

`model.artifact.file(ArtifactFile.SYSTEM_IR)` 等接口给出各产物的实际文件，`model.n_x`、`model.n_xdot`、`model.n_xd`、`model.n_u`、`model.n_p`、`model.n_y` 给出向量长度（本模型默认配置为 `n_x=17`、`n_xdot=17`、`n_u=26`、`n_p=20`、`n_y=103`）。需要跨进程复用时用 `artifacts._save(model.target_program, output_dir=...)` 落盘、`runtime.bind(path)` 装载，细节见[编译产物](/api/core/artifacts/index)。

## 边界与坑

| 现象 | 原因 |
| --- | --- |
| 配平跑不起来 | `TrimSolver` 与 `LinearizationSolver` 需要 CasADi 后端编译出的模型 |
| 配平不收敛 | 初值离解太远；用标定表反查悬停转速，并把 `motor_rpms` 的导数约束与初值放在同一量级 |
| A、B 形状与预期不符 | `x_keys`、`u_keys` 没写就是全通道；本模型的状态含四元数，姿态通道会展开 |
| JAX 与 NumPy 偏差超出预期 | JAX 默认使用 float32；初值、输入或 `dt` 不一致也会改变结果。先统一比较条件；严格参考需要 float64 时，在首次导入前显式配置 CPU x64 |
| 改了标定表后旧产物还在用 | `artifact.cache_hit` 为真表示命中缓存；换 `OperationContext.store` 或改 `OperationContext.cache` 重编 |
| 配平成功但仿真仍然漂移 | 线性化的工作点与仿真的初值不是同一个点；用 `LinearizationResult.x_op`、`u_op` 做对比 |

## 这一章用到的 API

- [quad 配置](/api/quad/config)：标定表字段与不确定度上界
- [std 配平](/api/std/runtime/trim/index)：`TrimSolver`、`TrimSpec`、`TrimResult`
- [std 线性化](/api/std/runtime/linearize/index)：`LinearizationSolver`、`LinearizationSpec`、`LinearizationResult`
- [core 编译产物](/api/core/artifacts/index)：`artifact.path`、`artifact.file(...)`、`_save`、`load`
- [core 后端与目标](/api/core/targets)：`targets.numpy`、`targets.casadi`、`targets.jax`
