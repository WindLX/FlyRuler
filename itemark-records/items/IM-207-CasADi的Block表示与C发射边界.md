---
id: IM-207
kind: fact
group: core
title: CasADi的Block表示与C发射边界
source: docs/dev/components/core/09-backend-lowering.md
source_kind: 文档
verification: verified
---

## 事实陈述

CasadiOptions 从同一份声明 IR 按 Block 选择 SX/MX，各求值阶段复用该决策；整机、共享动力学与积分以 MX 装配，model.sx/model.mx 的调用方视图独立保留。native、C++ 与 PX4 共用一次全图生成后的 C 符号/依赖计划，计算函数和大只读表具有唯一源归属，小型纯辅助函数可本地内联；导数先在完整 CasADi 图上构造。规范配置、策略版本与实现指纹参与既有缓存，C 单元和计划通过原 artifact 清单保存，不引入模型专用后端或自动插件发现。
