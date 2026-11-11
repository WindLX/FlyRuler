---
layout: home

hero:
  name: FlyRuler
  text: 飞行器建模、仿真、控制与可视化
  tagline: 用 Python 声明模型，编译到 NumPy、CasADi 与 JAX，推进状态、记录结果，再检查模型的实际行为。
  image:
    src: /fly_ruler.svg
    alt: FlyRuler
  actions:
    - theme: brand
      text: 快速开始
      link: /guide/quickstart
    - theme: alt
      text: 用户手册
      link: /guide/

features:
  - title: 声明式建模
    details: Block 声明状态、输入、参数与方程，System 负责组合、命名、连接并导出输出。模型是可检查的数据，不依赖隐式全局状态。
  - title: 一次声明，多个后端
    details: 同一份声明可以编译到 NumPy、CasADi 或 JAX。数组的存储表示不同，状态时序与数值结果必须一致，可以直接逐点比对。
  - title: 连续与离散混在一起
    details: 连续状态由积分器推进，离散状态按步更新，discrete_fn 一次返回新状态、输出与 effects，混合系统的每一步都可复现。
  - title: 记录与回读
    details: Recorder 把每一步写成 Parquet 和一份元数据，Loader 按完整路径读回任意信号；配平、线性化与仿真循环由标准库提供。
  - title: 产物可检查
    details: 每次编译都留下带清单的编译产物，Graph 可以浏览系统拓扑，Plot 可以查询落盘的曲线，缓存策略由你决定。
  - title: 一个工作区
    details: core、std、Graph 与 Plot 随 fly-ruler 统一发行；四个飞行器模型作为独立包按需安装，训练算法由应用选择。
---

## 三块入口

**用户手册** —— 从[安装](/guide/installation)到[首个完整任务](/guide/quickstart)，再到[声明式建模](/guide/concepts/modeling)、[编译与后端](/guide/concepts/compilation)、[混合状态与输出时序](/guide/concepts/state-timing)和[记录与回读](/guide/runtime/recording)。第一次使用 FlyRuler 从这里开始。

**开发者手册** —— [分层与源码导航](/dev/)、[core 内核](/dev/components/core)和[标准库](/dev/components/std)，说明每一层负责什么、改一个功能该从哪个模块进入、用什么命令验证。

**API 参考** —— [fly_ruler_core](/api/core/)和[fly_ruler_std](/api/std/)的公开接口，由源码里的 docstring 生成，包含签名、参数与返回说明。

## 最小安装

需要 Linux x86_64、Python 3.12+、uv、Rust 工具链和 just；在主仓根目录执行：

```bash
just setup
# 需要 CPU JAX 时
just setup jax
```

`just setup` 建立工作区共享的 `.venv` 并安装必需依赖，`just setup jax` 额外装入 CPU JAX。可选能力用 `uv sync --extra models`、`--extra rl` 显式选择，详细步骤见[安装与开发环境](/guide/installation)。
