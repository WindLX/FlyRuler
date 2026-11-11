---
id: IM-265
kind: work
group: core
title: A 撤回Torch目标与完整支持路径
status: done
completion_note: 完整撤回Torch生产支持、共享分支与依赖，保留旧目标纯读及明确执行拒绝；同步示例、工具、当前手册和生成API。
completion_evidence: smoke124通过；跨后端数值/AD/native batch/记录行为组222通过，一处既有工程导出断言已按保存图复用合同改为检查ModelProgram重lowering，定点3通过；旧Torch纯读/模型恢复/拒绝2通过；core/std严格类型与工具检查通过，docs check通过。
parent: IM-264
---

## 目标

删除Torch专属module及共享生成、恢复、类型、环境、记录、依赖与文档分支，缩小真实支持矩阵，不保留假adapter。

正式设计：docs/dev/components/core/17-stage-pipeline-design.md。

## 验收

- [x] 删除3个专属生产module、4个专属测试、1个示例；共享文件保留非Torch分支与参数，TorchTarget/TorchModel/TorchArray及python_batch生产/恢复路径清除。
- [x] NumPy/CasADi/JAX数值和AD、native batch与JAX vmap、资源/稀疏/Recorder通过实际interface验收。
- [x] 受支持清单版本的旧Torch保存物可纯读describe/topology；目标读取/绑定明确unsupported，不提示安装Torch、不静默转NumPy。
- [x] extras/冗余all别名/check-torch/test-torch/benchmark/文档工具同步；锁文件用uv重解析，保留JAX仍可达的CUDA依赖，不卸载用户其他环境。
- [x] 当前文档/生成参考和术语随实现更新，历史发布与已完成记录保留原事实。

## 阶段 interface 与责任

固定保留矩阵→删除专属实现→剥共享分支→依赖/工具/说明同步。检查Torch专属与共享责任，不按关键词全文件删除；ArrayT扩展合同保留。

## 修改与下游范围

runtime/torch.py、torch_batch.py、std/env/torch.py及专属tests/example；targets/backends/compiler/codegen的6模板与lowerer/ops/artifacts/types；std env/Record、pyproject/lock/just、docs/reference。Rust/FFI没有Torch专属实现。

## 当前下一步

本项完成；后续阶段和最终消费已由IM-264下各子项验收。

## 进展

2026-11-11：已形成详细设计与验收契约，本项待实施；本轮仅设计，不移动、删除或修改业务实现。
- 2026-11-11：实现已撤回Torch专属module、共享生成/类型/恢复分支、依赖及工具，uv重新解析锁保留JAX可达CUDA依赖；同步现行手册与生成API，退役IM-122并收窄IM-123。smoke 124通过；旧Torch目标纯读/模型恢复/执行拒绝2项通过。保留矩阵的数值/AD/native行为组正在执行；文档check通过，benchmark类型检查发现一处冗余cast待修复。
- 2026-11-11：补充：cubic四节点解析值/导数在NumPy、CasADi、JAX三后端3项通过；core/std与工具静态检查通过，现行文档check通过。A实施验收完成。

## 历史进展
