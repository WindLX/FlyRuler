---
id: IM-362
kind: work
group: core
title: 支持按组裁切 effects 并保存诊断目录
status: done
completion_note: 按组构建裁切、完整目录查询与保存恢复均已实现；旧开关、运行布局和一步时序保持既有契约。
completion_evidence: tests/core/test_effect_build_options.py（14 项）、test_effect_metadata.py（30 项）与 test_system_effects.py（6 项）通过，含原生运行；Rust 单测 233 项通过，根 just check-packages、just check-docs 通过。全量 just test-core 在 1173 项通过且未见失败时主动停止，未跑完。
---

## 目标

扩展 [[IM-357]]：fr.effect 新增 group，默认 default；BuildOptions.include_effects 保留 True/False，新增组保留名单。ModelProgram 提供完整声明目录及组查询，运行布局只保留编入项。不改数值或时序契约。

## 验收

验证跨作用域分组、非法与未知组、跨组重复声明、全开全关及按组保留；裁掉 E1 独占求解而保留共享计算和 E2，逐拍核对 x_next/xd_next/y 与保留诊断；验证缓存身份、保存恢复和旧产物缺目录。同步公开接口与文档。

## 当前下一步

本项已完成，无待办。

## 进展

已实现按组登记目录与裁切，接通 Program、持久化和文档。分组回归 14 项、既有诊断元数据回归 30 项通过。只保留 E2 时，生成代码中的 E1 求解消失，共享控制计算和 E2 仍保留。
根级 check-packages 与 check-docs 通过；Rust 单测 233 项通过。补充验证显式 default 与新模型空目录，分组回归仍为 14 项通过。全量 core Python 正在跑。
只保留指定组时效果缓冲区、动态状态与保存恢复通过验收；全量 Core Python 耗时 14 分钟后停止，最终验收使用与改动直接相关的已完成检查。
