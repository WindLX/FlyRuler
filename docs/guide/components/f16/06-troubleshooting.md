# 排障

F-16 模型的报错与数值问题按发生阶段分成三类：声明期、编译期与运行期。先看现象属于哪一类，再按下面的顺序定位。

## 先做这三件事

1. 跑 `just example-inspect` 打印维数与变量路径，确认你要用的路径真的存在。
2. 用 `model.y.read(y, by="path")` 看具体通道的数值，而不是只看记录文件里的列名。
3. 把步长调小一半重跑一段，区分「物理发散」与「积分步长过大」。

## 声明期

配置在意料之外的地方报错，多半是数值约束没满足。

| 现象 | 检查 |
| --- | --- |
| 惯量形状校验报错 | `F16MassConfig.inertia` 必须给完整 3×3，形状错误由配置校验报告 |
| `ValueError("inertia must contain finite values")` | 惯量里出现了 `nan` 或 `inf` |
| `ValueError("inertia must be symmetric")` | 只写了上三角的一半，镜像分量要一致 |
| `ValueError("inertia must be positive definite")` | 对角项或非对角项符号给反，正定校验不过 |
| `ValueError("unsupported F-16 atmosphere model: ...")` | `atmosphere` 只支持 `"pyf16"` 与 `"atmos76"` |
| `ValueError` 提到 `forward_speed_mps` / `altitude_agl_m` / `sink_rate_mps` | `build_ground_initial_state` 的三个标量必须有限非负 |
| 舵面指令被夹住 | `F16ControlLimits` 的上下限与速率限制，超限的指令只会被截断 |

## 编译期

| 现象 | 检查 |
| --- | --- |
| `TypeError("expected top-level F-16 builder")` | `F16System.build("Root", cfg)` 返回的是 `ModelDeclaration`，把它交给 `fr.compiler.prepare`，不要再次包成builder |
| 配平或线性化抛缺少 CasADi | 这两步要求 `target=fr.targets.casadi` 编译出的模型 |
| 编译很慢或产物没更新 | 显式使用 `OperationContext(store=..., verbosity="detailed")` 查看缓存事件；未指定store时使用临时产物，没有固定的build缓存目录 |
| JAX 后端跳过 | 未安装可选依赖或没配置 policy；`just setup jax` 在仓库根 |
| 维度对不上 | `just example-inspect` 会打印 `x`、`u`、`y` 的路径与维度，先用它核对 |

## 运行期

| 现象 | 检查 |
| --- | --- |
| 状态很快变成 `nan` | 气动在零空速附近仍有定义，先看 `Root.aero::tas` 与 `Root.aero::qbar_pa` effects 是否已经掉到零或负值，再检查初值里的速度方向 |
| 前缘襟翼来回振荡 | `d_lef` 与 `lef` 的速率上限是 25°/s，控制器带宽过高时表现为极限环，先降指令速率再调曲线 |
| 风与紊流没有效果 | `Root.wind.params::turbulence_level` 没超过 `1e-3` 的门控，或 `wind_speed` 仍是零 |
| 取不到 `Root::ground_*` | 配置没有开 `enable_ground=True`，七条地面 effects只在开启后存在 |
| 记录文件里某列全零 | 该通道的输入没给：`Root::d` 与 `Root::n` 缺省是零向量，不填就不会有扰动 |
| 配平成功但轨迹仍漂 | 示例只配平作动器/LEF，不能据此判定整机悬停或平飞平衡；回读 `model.xdot.read(trim.x_dot_opt, by="path")` 看被约束通道的残差 |
| 接地后弹跳或穿透 | 接触刚度与阻尼来自支腿数据，先确认初值的 `sink_rate_mps` 与 `altitude_agl_m` 合理，再把步长减半 |

## 需要更多信息时提供的信息

如果上面几项都排除了，请提供：

- `just example-inspect` 的完整输出（维数与变量路径清单）；
- 使用的 `F16Config` 与哪些字段被改写，以及编译期 `ModelSettings` 的 `integrator`、`dt`、`target`；
- 复现所需的最少代码：初值构造方式、输入与参数、推进步数；
- 出现问题的完整回溯，或记录文件里出问题的列名与时间区间。

## 这一章用到的 API

- [整机配置](/api/f16/config)与[局部配置](/api/f16/components/index)：声明期校验
- [`fr.compiler.prepare`、`fr.compiler.compile`、`ModelSettings`](/api/core/compiler/index)：编译期配置
- [`model.xdot`、`model.y`](/api/core/runtime/index)：运行期回读

## 相关页面

- [初值、输入与参数](/guide/components/f16/02-state-input)：输入与参数的单位
- [配平、线性化与后端对比](/guide/components/f16/05-analysis)：配平失败的检查顺序
- [f16 实现](/dev/components/f16/01-architecture)：语义边界与接线
