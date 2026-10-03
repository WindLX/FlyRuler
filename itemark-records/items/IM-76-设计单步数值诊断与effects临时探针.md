---
id: IM-76
kind: work
group: core
title: 设计单步数值诊断与effects临时探针
status: todo
completion_note: ''
completion_evidence: ''
---

## 目标

已确认设计：未来入口 fr.debug.diagnose_step(model, snapshot, entry="discrete", paths=...)，支持 continuous/discrete。用户掌控循环，工具只诊断生成的单步函数，不接管循环、不修改用户状态、不自动处理 episode。本轮仅记录设计，不实现工具，也不生成未实现的正式 API 页。

snapshot 保存 t/x/xd/u/p、原后端、数组 dtype/shape。effects 是既有调试观察通道；临时探针复用路径与表达式体系，加入独立诊断程序保留根，无需改变原模型 export/effects，原模型接口与产物不变。

所有内置后端检查实际输入和返回值有限性并记录失败快照。NumPy 诊断复用现有 SSA 表达式程序，记录积分阶段、约束、离散更新、最终观测以及 Block、算子、中间值。报告区分原后端证据、NumPy 参考重放、额外探针；保存观察到的首个非有限值与其输入，但不自动认定根因。未传播到返回值或仅额外探针出现的异常单独标注。

JAX/CasADi/native 参考重放注明后端与精度，不承诺复现 JIT/native 内部现场。NumPy 不支持的计算明确报告，不静默替代。快照和报告采用 JSON 元数据与 NPZ 数值载荷；定位使用完整路径、阶段、算子、表达式 ID。本版不设计 DSL 行断点、状态编辑或交互 IDE。

## 验收

后续实现须覆盖各单步阶段异常、effects 探针、被掩盖的中间非有限值、额外死分支探针、参考重放未复现以及不支持算子。原模型状态与产物不得改变；证据来源和精度明确；快照可搬迁读取。设计已确认不等于工具已实施。

## 当前下一步

本轮完成设计记录；待独立实施授权后拆分诊断程序、快照、证据报告和后端验证子任务。

## 进展

2026-10-03：用户批准上述完整设计，明确本轮不实现 debugger。
2026-10-03 已核对可复用实现入口：packages/fly_ruler/python/fly_ruler_core/codegen/python/expression_program.py提供SSA绑定/结果/表达式ID；templates/system_functions.jinja2与discrete_function.jinja2定义动力学、积分、约束、转移、最终观测阶段；runtime/model.py的inspect保留完整IR、计划和资源。IM-75保存完整材料，执行裁切不销毁后续临时探针所需信息。NumPy诊断应复用此链路，不再建平行解释器；本轮没有fr.debug模块或正式API页。

## 历史进展
