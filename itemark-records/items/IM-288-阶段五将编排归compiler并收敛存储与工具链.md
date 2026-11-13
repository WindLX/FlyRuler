---
id: IM-288
kind: work
group: core
title: 阶段五将编排归compiler并收敛存储与工具链
status: todo
completion_note: ''
completion_evidence: ''
parent: IM-283
depends_on:
- IM-287
---

## 目标

拆解 artifacts/publication.py：prepare_model 转 compiler/prepare；目标身份与缓存决策转 compiler/_identity.py、_generation.py；工具链探测/CMake 从 codegen/casadi/builder.py 转 compiler/_native.py。artifacts 留通用存储、codec、锁、暂存、原子提交与闭包复制；projects 拥有工程导出编排。

设计契约：docs/dev/components/core/19-system-architecture.md。

## 验收

- store 不接收 builder、不探测工具链、不运行生成回调；artifacts 不导入 compiler/codegen/runtime。
- codegen 不导入 compiler/runtime，完整模型保存不经 codegen AssetManifest；目标活资产筛选仍正确。
- 真实 reuse/refresh/readonly 命中与缺失行为、失败不发布半成品、目录搬迁与依赖闭包正确。
- native 真正 CMake 构建并执行；源码工程真实独立构建，生成/导出不加载新扩展或创建 RuntimeInstance。
- 模型、目标、工程身份区分同名不同方程/资源/布局；共享缓存运行得到各自预期值。
- 未增加平行 store、通用 Manager、每阶段同义结果包装或兼容转发。

## 迁移范围与接口

迁移 publication.py 的 prepare/publish_target/_target_inputs 等具体行为，store.locate_plan 的编译身份逻辑回 compiler；codegen/casadi/native.py 留源码生成，project.py 留工程内容。临时目录所有权和运行对象存活期一并处理。

## 当前下一步

等待依赖交付，先读对应接口与有效证据，再实施本阶段；不提前搬迁其他阶段共享写区。

## 进展

仅完成计划，未开始实现。
2026-11-13架构复核：确认剩余职责包括artifacts/publication的_target_inputs/工具链探测/emit回调、store.locate_plan/plan_key的编译身份，以及codegen/casadi/builder的CMake执行；codegen/python/generator仍直接使用runtime.backend和runtime.functions，须落实本项codegen不依赖runtime的既有验收。新功能IM-293依赖本项完成工具链归属，但不作为本项或IM-283的新增完成条件；先迁移既有行为，不提前实现任意CMake参数。

## 迁移交接

IM-287已交付artifacts.target的目标对象与显式执行契约；model不再持有目标或生成请求，codec不依赖codegen/compiler/runtime。publication仍拥有_target_inputs/_publish_target及工具链探测，保留至本阶段迁移；运行辅助数学生成入口现为私有名，目标格式版本1负责旧目标失效。等待用户授权，不自动开始。
