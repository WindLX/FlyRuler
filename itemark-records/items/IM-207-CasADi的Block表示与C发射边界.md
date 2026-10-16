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

CasadiOptions 从同一份声明 IR 按 Block 选择 SX/MX；BlockCompilation 集中拥有表示/内联规则、最小阶段依赖、函数共享与初始化，内部使用不可变 BlockDecision，持久化时才转字段记录。整机、共享动力学与积分以 MX 装配，model.sx/model.mx 调用方视图独立保留。缓存与 bundle 共用后端恢复，CasADi 直接恢复标准共享函数流，不执行生成源码。native、C++ 与 PX4 共用一次全图生成后的类型化 C 符号/文件计划，再统一发射；计算函数和大只读表具有唯一归属，工作区保持独立，导数先在完整 CasADi 图上构造。配置、策略版本与实现指纹进入既有缓存，C 单元通过原 artifact 清单保存；LTO/IPO 归 CMake，不属于符号计划。
