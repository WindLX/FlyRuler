---
layout: home

hero:
  name: FlyRuler
  text: 飞行器建模、仿真与控制工具链
  tagline: 以 Signal-first 声明模型，用统一的编译、运行时与连接 SDK 覆盖从动力学验证到实时联调的完整工作流。
  image:
    src: /fly_ruler.svg
    alt: FlyRuler
  actions:
    - theme: brand
      text: 开始建模
      link: /guide/quickstart
    - theme: alt
      text: 开发者手册
      link: /dev/

features:
  - icon: ⚙️
    title: Signal-first 建模
    details: 通过 @fr.block、@fr.system、完整路径变量布局和可诊断编译器声明连续、离散与流形状态模型。
  - icon: 🔁
    title: 多后端与原生目标
    details: 在 NumPy、CasADi、JAX 间保持模型语义，并可导出 Python native、C++ project 或 PX4 external module。
  - icon: ⏱️
    title: 仿真运行时与记录
    details: 使用 sync 或 asyncio realtime loop 组织多频率任务，以 Recorder/Parquet 保存权威数据，以 Proto telemetry 实时检查和回放。
  - icon: 🛩️
    title: 联调与生态连接
    details: 通过 Plot、Graph、fly_stick、fly_ruler_proto 与 PX4 HIL/SITL SDK 连接模型、控制器、设备和可视化。
---

FlyRuler 面向需要同时关心物理模型、数值一致性和工程集成的飞行器开发者。先从 [快速开始](/guide/quickstart) 构建最小模型；已有模型或控制器时，可进入 [端到端工作流](/guide/workflow) 选择 Recorder、native codegen、Plot、PX4 或协议运行时。
