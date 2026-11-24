# quad：四旋翼模型

`fr_quad` 把一架小型四旋翼整理成可以直接编译执行的模型包：刚体方程用 std 的六自由度块，推进由实测的电机与螺旋桨标定表驱动，X 型布局给出滚转、俯仰与偏航力矩，另有 NED 风、四点多点地面接触、运行时不确定度参数和 19 通道传感器向量。它负责「从归一化电机指令到完整状态轨迹」这一段：给指令与风，得到位置、速度、姿态、转速与接触力。

这一页给出定位与最小闭环，具体能力按章展开，从[组装与配置](/guide/components/quad/01-build)读起即可。

想先跑一次模型？从案例[「观察自由落体与触地」](/examples/aircraft/quad)开始。

## 能做什么

| 你想要的能力 | 入口 | 在哪一章 |
| --- | --- | --- |
| 组装整机系统 | `QuadSystem` | [01 组装与配置](/guide/components/quad/01-build) |
| 从 TOML 读标定表与机体参数 | `load_config`、`QuadRotorConfig` | [01 组装与配置](/guide/components/quad/01-build) |
| 构造水平静止初值 | `build_initial_state` | [02 初值、输入与参数](/guide/components/quad/02-state-input) |
| 给归一化指令、风与噪声 | `build_input`、`QuadPaths` | [02 初值、输入与参数](/guide/components/quad/02-state-input) |
| 推进、读取物理反馈并记录 | `model.discrete_fn`、`read_observation`、`Recorder` | [03 推进与记录](/guide/components/quad/03-simulate) |
| 开四点多点地面接触 | `GroundContact`、`GroundContactConfig` | [04 地面、风与扰动](/guide/components/quad/04-scenarios) |
| 给质量、推力与阻力加运行时不确定度 | `MassConfig`、`RotorLoadsConfig` | [04 地面、风与扰动](/guide/components/quad/04-scenarios) |
| 电机部分配平与线性化 | `TrimSolver`、`LinearizationSolver` | [05 配平、线性化与后端对比](/guide/components/quad/05-analysis) |
| 跨后端对比与产物检查 | `backend_compare.py`、`inspect_model.py` | [05 配平、线性化与后端对比](/guide/components/quad/05-analysis) |

刚体方程、重力与地面接触的实现来自 std，模型包提供布局、标定表与默认配置。飞行控制、导航与状态估计不在模型包内；遇到不符合预期的数值先看[排障](/guide/components/quad/06-troubleshooting)。

## 安装

模型由[独立仓库](https://github.com/WindLX/fr_quad)管理，依赖官方 PyPI 的 `fly-ruler>=0.3.6`。在工作区先运行 `git submodule update --init models/fr_quad`，再进入 `models/fr_quad` 执行 `just setup`，使用独立锁文件与环境；导入名为 `fr_quad`。需要 JAX 后端时安装 `models/fr_quad/pyproject.toml` 里声明的 `jax` 可选依赖，GPU 对应 `jax-cuda12`、`jax-cuda13`。

## 最小闭环

从 `config.toml` 读参数、编译、构造初值、推进 300 步并落盘：

<<< @/../models/fr_quad/examples/simulate.py#quad-1

这段代码就是 `just example-simulate`。六个示例脚本与各自的 recipe 汇总在[推进与记录](/guide/components/quad/03-simulate)。

## 教程目录

| 章 | 回答的问题 |
| --- | --- |
| [01 组装与配置](/guide/components/quad/01-build) | 八个块怎么接起来，参数从哪儿来，编译期要定什么 |
| [02 初值、输入与参数](/guide/components/quad/02-state-input) | 初值怎么造，三个根输入与运行时参数怎么给 |
| [03 推进与记录](/guide/components/quad/03-simulate) | 一步怎么推，输出怎么按路径读回，记录怎么落盘 |
| [04 地面、风与扰动](/guide/components/quad/04-scenarios) | 起降与自由落体、风与不确定度、常见扰动场景 |
| [05 配平、线性化与后端对比](/guide/components/quad/05-analysis) | 电机稳态、A/B/C/D 与三个后端的差异 |
| [06 排障](/guide/components/quad/06-troubleshooting) | 现象到原因的对照与自查顺序 |

## 相关页面

- [std 组件](/guide/components/std)：复用的 `RigidBody6DOFQuaternion`、`ConstantGravity`、`GroundContact` 与 `Recorder`
- [安装](/start/installation)：工作区环境与两个图工具的安装方式
- [记录与回读](/guide/runtime/recording)：`Recorder` 与 `Loader` 的参数与文件结构
- [quad 实现](/dev/components/quad)：分层、块组织、参数校验与验证入口
- [API 参考](/api/quad/index)：`fr_quad` 的完整签名与示例
