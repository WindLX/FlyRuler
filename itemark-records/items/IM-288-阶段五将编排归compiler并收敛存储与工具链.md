---
id: IM-288
kind: work
group: core
title: 阶段五将编排归compiler并收敛存储与工具链
status: done
completion_note: 已完成编排、编译身份与CMake工具链归属迁移，通用存储不再接收声明或生成回调；移除codegen/runtime反向依赖，交付_numeric共享叶子、源码结果适配及目标格式2，并同步调用者、测试与文档。
completion_evidence: packages/fly_ruler/python/fly_ruler_core/compiler/_identity.py、_generation.py、_native.py；artifacts/_publication.py、store.py；projects.py；tests/core/test_program_pipeline.py、test_native_toolchain.py。生命周期68项、数值与资源118项、缓存与提供者23项、工具链22项（失败项修复后单项通过），JAX真实AD/JIT验收通过；core 1402项可收集。just check-packages、最终_check-python-core、just check-docs及最终API生成/漂移均通过。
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

compiler/_identity.py拥有计划与目标身份；compiler/_generation.py拥有目标缓存/生成/发布编排；compiler/_native.py拥有工具链与CMake；projects.py拥有工程身份、缓存与交付。artifacts/_publication.py仅提供通用事务/闭包/模型事实序列化，store仅提供给定身份的定位、文件完整性、锁与提交。_numeric为生成与运行共用的数值叶子；生成四元组在runtime绑定侧转换为公开结果类型。

## 当前下一步

本阶段完成，改动保留未提交，等待用户审查与提交授权。IM-289为后续完整下游和发行契约验收；IM-293为独立CMake参数功能，本轮未实现。

## 进展

仅完成计划，未开始实现。
2026-11-13架构复核：确认剩余职责包括artifacts/publication的_target_inputs/工具链探测/emit回调、store.locate_plan/plan_key的编译身份，以及codegen/casadi/builder的CMake执行；codegen/python/generator仍直接使用runtime.backend和runtime.functions，须落实本项codegen不依赖runtime的既有验收。新功能IM-293依赖本项完成工具链归属，但不作为本项或IM-283的新增完成条件；先迁移既有行为，不提前实现任意CMake参数。
IM-287已提交为e754fb4。目标身份/指纹归compiler/_identity.py，目标缓存与发射编排归compiler/_generation.py，工具链探测及CMake归compiler/_native.py，工程缓存与交付归projects.py。artifacts/_publication.py仅保留通用事务/闭包/模型序列化；store删除builder、计划身份与无调用者的closure_key路径。
codegen改用私有符号追踪接口，不再构造RuntimeFunctions或依赖runtime类型；生成源码返回四元组，runtime绑定时转换为公开NamedTuple，保留数组身份和调用关键字。共享数值工厂移到_numeric叶子包，生成与执行都不再反向依赖；删除空jax生成包。目标格式版本2拒绝旧源码闭包，ModelProgram版本2保持可恢复。
行为验收：生命周期组67项通过后修复纯检查入口的重型导入并单项通过；数值/资源/目标组117项通过，新增禁止runtime导入的五目标资源生成验收修复测试路径后通过；缓存与提供者23项通过；工具链21项通过后修复历史copy_file patch名并单项通过。core 1402项测试可完整收集；未增加配置文本测试，未运行全量数值/GPU/真实Windows构建。
最终门禁通过：check-packages（Rust fmt/clippy、core/std类型/示例与发行脚本静态检查）、check-docs（构建/链接/正文/API/docstring/漂移）、最终core窄检查与API再生成/漂移检查。JAX矩阵资源真实AD、变换和JIT验收通过；未运行全量数值轨迹、GPU或真实Windows构建。两处首次行为失败分别是纯检查入口的重型导入和新测试错误Root路径，均修复并复验；工具链测试的历史私有helper patch名同步修复。

## 迁移交接

IM-287已交付artifacts.target的目标对象与显式执行契约；model不再持有目标或生成请求，codec不依赖codegen/compiler/runtime。publication仍拥有_target_inputs/_publish_target及工具链探测，保留至本阶段迁移；运行辅助数学生成入口现为私有名，目标格式版本1负责旧目标失效。等待用户授权，不自动开始。
