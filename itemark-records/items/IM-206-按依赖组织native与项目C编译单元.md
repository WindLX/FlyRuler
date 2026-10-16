---
id: IM-206
kind: work
group: core
title: 按依赖组织native与项目C编译单元
status: done
completion_note: 公共C发射计划、多单元构建、共享只读数据和artifact恢复已交付；保留Release/O3及原ABI，最终回归与合成计时通过。
completion_evidence: packages/fly_ruler/python/fly_ruler_core/codegen/casadi/units.py; packages/fly_ruler/tests/core/codegen/test_compilation_units.py; packages/fly_ruler/benchmarks/compilation/2026-10-16-hybrid.json; docs/dev/components/core/09-backend-lowering.md
---

## 目标

C：用户于2026-10-16要求完成A/B后继续实现native按函数依赖去重并分单元构建；由当前会话自行实现，不使用subagent，不修改fr_flexop，不提交或发布。

## 验收

- 复用native及C++/PX4工程导出的公共C发射计划，显式内部符号与依赖，不用正则切combined.c。
- 共享内核与大const资源仅定义一次；保留公开ABI、参数动态性、独立可变工作区、缓存与artifact恢复。
- CMake真实并发构建多个独立运算单元，保持Release/O3；禁用跨单元LTO/IPO并核对pybind11 extras。
- 覆盖native、batch工作区隔离、项目导出及适用CI检查；提供合成公开复现、冷编译/RSS/稳态证据。

## 当前下一步

按用户最新授权提交本轮A/B/C到main，不包含fr_flexop，不推送或发布；随后单独回顾编译链路的模块组织，交付架构候选供选择。FLEXOP真实模型验收由独立模型仓接续；Windows实机构建与PX4 SITL未在本机完成。

## 进展

- 2026-10-15：C公共发射采用一次全图CodeGenerator去重，再以C AST建立符号/依赖与唯一源归属；大表单独数据TU，小无状态helper本地inline，native/C++/PX4共用，源码单位归档进既有manifest。模板对地址不可观察的cubic系数表显式标记，按类型/维度/完整字面值精确合并到单份const，不处理普通provider静态对象。调查中“force_canonical导致大输入复制”的假设被独立C复现否定：它改变稀疏元数据压缩，matrix C工作区仍57；已撤去临时手写with_mem描述表，保留原with_mem+canonical ABI。Cpp工作区改消费生成头文件的实际尺寸，避免误用解释器sz_w。
- 2026-10-15：2026-10-16：最终候选已完成同Block同程序阶段的函数体复用，并用一个CasADi FileSerializer向量保存跨入口共享身份；缓存与bundle恢复后单份dynamics/flow_integrated回归通过，保留原单入口文件。最终串行三进程合成冷compile矩阵4.09s、4096输出表4.22s、稀疏5.31s；同份14单元八Block源码交错重编译单任务15.04s/双任务7.75s，原始系列已入库。与仅A/B相比小模型冷编译增加0.13–0.72s、wrapper最大子进程约432MiB，文档明确记录取舍；完整core/std/release/examples及最终分组检查进行中。
- 2026-10-15：最终验证：CPU/x64环境执行core/std/release/examples共1447 passed、54条件skip、2 subtests passed；生成C值/Jacobian/JVP/VJP/HVP、native并发工作区、batch、artifact与C++/PX4导出布局包含在回归中。just check-packages通过（Rust fmt/clippy、core/std strict类型及发行/RL静态检查），已有同候选适用的check-models/check-toolkit及四官方模型回归通过。just check-docs和文档运行门禁通过；文档24项工具单测、图示和真实教学源通过，修复sparse_matvec在数学索引表的遗漏。Rust229项已通过且随后无Rust变更。真实Windows native和PX4 SITL未运行；FLEXOP未改动。
- 2026-10-16：用户于2026-10-16追加授权：将本轮A/B/C相关修改提交到main，排除fr_flexop，不推送、不发布；提交后对新增编译链路开展架构评估，先交候选报告。
