# gtm：运输机模型

`fr_gtm` 把 NASA Generic Transport Model 的公开气动、推进与质量数据建成一个可编译、可仿真、可配平线性化的运输机模型：默认 25 维状态覆盖刚体运动、三个舵面位置、可配置发动机油门滞后与 Dryden 大气紊流滤波器，21 通道观测给出气流角、过载、姿态与速度。它同时提供全尺寸与缩比两套模型、四种襟翼与起落架构型，以及一个可选的起落架地面接触系统。

这一页给出定位与最小闭环，具体能力按章展开，从[组装与配置](/guide/components/gtm/01-build)读起即可。

## 能做什么

| 你想要的能力 | 入口 | 在哪一章 |
| --- | --- | --- |
| 构建运输机模型 | `GTMSystem`、`GTMConfig.default` | [01 组装与配置](/guide/components/gtm/01-build) |
| 选择尺度与构型，或从 TOML 覆盖字段 | `GTMConfig.default(is_fullscale, mode)`、`Mode`、`GTMConfig.from_toml` | [01 组装与配置](/guide/components/gtm/01-build) |
| 取平飞初值或跑道相对初值 | `build_initial_state`、`build_ground_initial_state` | [02 初值、输入与参数](/guide/components/gtm/02-state-input) |
| 给舵面、油门与紊流白噪声 | `Root::u`、`Root::d`、`Root::n` | [02 初值、输入与参数](/guide/components/gtm/02-state-input) |
| 指定油门滞后的配平初值 | `build_initial_state(..., throttle=...)`、`EngineLagConfig.trim_state` | [02 初值、输入与参数](/guide/components/gtm/02-state-input) |
| 推进、按路径读输出并落盘 | `model.discrete_fn`、`model.y.read`、`Recorder` | [03 推进与记录](/guide/components/gtm/03-simulate) |
| 开起落架地面接触 | `GTMConfig.default(enable_ground=True)` | [04 地面运行、风与扰动](/guide/components/gtm/04-scenarios) |
| 给稳态风、紊流与不确定度 | `Root.wind.params::`、`Root.mass::weight_unc`、`Root.aero::c_static_unc` | [04 地面运行、风与扰动](/guide/components/gtm/04-scenarios) |
| 配平与线性化 | `TrimSolver`、`LinearizationSolver` | [05 配平、线性化与后端对比](/guide/components/gtm/05-analysis) |
| 跨后端对比与产物检查 | `backend_compare.py`、`inspect_model.py` | [05 配平、线性化与后端对比](/guide/components/gtm/05-analysis) |

配平与线性化要求 CasADi 后端。接入飞行手柄与 Proto 遥测的脚本在 `models/fr_gtm/examples/fly_stick_gtm.py`，遇到与预期不符的数值先看[排障](/guide/components/gtm/06-troubleshooting)。

## 安装

模型包是仓库 uv workspace 的成员，环境准备见[安装](/guide/installation)，在仓库根执行 `just setup`；导入名与发行名不同，用 `import fr_gtm`。JAX 后端通过 extra 安装：`cd models/fr_gtm && uv sync --extra jax`。飞行手柄与 Proto 依赖是可选项，在 `models/fr_gtm/` 下执行 `just setup-stick` 校验可导入性。

编译默认模型并取配置：

```python
import fr_gtm

cfg = fr_gtm.GTMConfig.default()
```

## 最小闭环

编译、构造 1000 m 与 100 m/s 的平飞初值、推进 100 步并落盘：

<<< @/../models/fr_gtm/examples/simulate.py#gtm-1

这段代码就是 `just example-simulate`。九个示例脚本与各自的 recipe 汇总在[推进与记录](/guide/components/gtm/03-simulate)。

## 教程目录

| 章 | 回答的问题 |
| --- | --- |
| [01 组装与配置](/guide/components/gtm/01-build) | 尺度与构型怎么选，七个块怎么接，编译期要定什么 |
| [02 初值、输入与参数](/guide/components/gtm/02-state-input) | 两种初值怎么造，发动机滞后状态怎么配平，三个根输入与 33 维参数怎么给 |
| [03 推进与记录](/guide/components/gtm/03-simulate) | 一步怎么推，21 通道输出怎么按路径读回，记录怎么落盘 |
| [04 地面运行、风与扰动](/guide/components/gtm/04-scenarios) | 起飞滑跑与接地、稳态风与 Dryden 紊流、不确定度与噪声 |
| [05 配平、线性化与后端对比](/guide/components/gtm/05-analysis) | 部分配平、A/B/C/D 与四种后端的差异 |
| [06 排障](/guide/components/gtm/06-troubleshooting) | 现象到原因的对照与自查顺序 |

## 相关页面

- [std 组件](/guide/components/std)：复用的 `SimpleActuator`、`RigidBody6DOFQuaternion`、`GroundContact` 与 `Recorder`
- [安装](/guide/installation)：工作区环境与两个图工具的安装方式
- [记录与回读](/guide/runtime/recording)：`Recorder` 与 `Loader` 的参数与文件结构
- [gtm 实现](/dev/components/gtm)：分层、气动表契约、参数派生与验证入口
- [API 参考](/api/gtm/index)：`fr_gtm` 的完整签名与示例
