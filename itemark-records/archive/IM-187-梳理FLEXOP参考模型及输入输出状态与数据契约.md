---
id: IM-187
kind: work
group: workspace
title: 梳理FLEXOP参考模型及输入输出状态与数据契约
status: in_progress
completion_note: ''
completion_evidence: ''
---

## 目标

梳理 model_flexop_OLP 的 fullO 完整非线性模型及其完整全阶 LPV 模型，形成输入、输出、状态、模块与数据格式、shape、物理含义文档。本阶段不实现模型；不使用 subagent。已有配平数据作为初始参考，后续可尝试 FlyRuler 自有配平工具。

## 验收

- 用户确认参考配置与系统边界。
- 文档列出模块连接、输入/输出/状态的名称、单位、坐标系、shape 与来源。
- 区分原始 MAT 数据与初始化生成数据，列明 shape、内容、消费模块和转换关系。
- 按阶段交由用户审阅，重要未决问题对应具体来源与下一步。

## 当前下一步

本事项已迁移至 models/fr_flexop 的独立 Itemark，后续在该目录按标题「梳理FLEXOP参考模型及输入输出状态与数据契约」查询。本记录归档，仅保留迁移前历史，不继续维护工作状态。

## 进展

2026-10-15：读取根、模型与文档目录规范；查阅本地 flexop_setup.m、init4sim.m 以及 OLP 顶层 SLX。默认配置为 fullO；fullO 使用 50 个柔性模态，lowO 选取 9 个模态并包含气动滞后降阶与系数修正；OLP 顶层端口名为 U_C 和 Y_M。当前仅核实顶层端口名，未推断其数值维数。用户要求禁止 subagent，已中断先前探索，后续由主助手直接调查。模型与数值代码未修改。
2026-10-15：用户确认 fullO、完整非线性与完整全阶 LPV、仅复刻 OLP、不包含闭环；原配平算法为 P-code，先用已有配平结果，后续可尝试 FlyRuler 自有配平。直接解析 SLX 和 MAT：19 通道增量输入、96 通道测量；原始 model_flat 无 trim 字段，原始气动 D 为 56×1040，而脚本重建滞后实现为 544 维；连续积分状态按脚本与有效块推导为680维，另有Memory不能混计。注释掉的 Gust、Landing Gear、Loads、Dryden不纳入有效状态。发现外部左右交错舵序与气动数据舵序不同，以及配平6输入与OLP19输入不同。SciPy whosmat 不能列出 hbl opaque 对象，改为 loadmat 后确认 opaque 类型，未解析其频率参数。未运行原配平或模型数值仿真。
2026-10-15：按用户要求将解析与术语移入 FLEXOP 自己的 docs/，撤回本次根 docs 的正文、导航和术语修改，保留他人既有 ROS2 导航。模型 README 链接到本地文档。原根文档位置的历史记录仅描述当时动作，当前入口以当前下一步为准。
2026-10-15：模型本地 reference-model.md、glossary.md 及 README 的 Prettier 格式检查通过，本地文档链接检查通过。本阶段未运行模型仿真、配平或 LPV 数值对照；配平快照与 LPV 文件位置仍需定位。
2026-10-15：已迁入 models/fr_flexop/itemark-records/，独立项目分配的本地事项编号为1，fullO术语编号为2；完整进展与未决问题已携带。根工作区记录归档；不把模型理解工作标为完成。

## 历史进展
