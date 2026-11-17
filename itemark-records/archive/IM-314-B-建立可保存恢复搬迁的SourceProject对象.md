---
id: IM-314
kind: work
group: core
title: B 建立可保存恢复搬迁的SourceProject对象
status: done
completion_note: 正式源码工程对象、闭包保存恢复和单一模型设置投影已交付，两资源模式搬迁后真实C++构建与数值验收通过，相关消费者/文档/静态门禁通过。
completion_evidence: packages/fly_ruler/tests/core/test_source_project.py；packages/fly_ruler/tests/std/runtime/graph/test_graph.py；docs/dev/components/core/11-artifact-lifecycle.md；本记录证据分节与 /tmp/fr-im314-*.log
parent: IM-312
depends_on:
- IM-313
---

## 目标

SourceProject(program, description, artifact) 成为正式只读对象。ProjectDescription 固定项目类型、名称、库目标、构建要求、资源/denormal 模式、实际执行与优化/生成来源；output_dir 和 build_hint 派生，不存重复路径，不混入导出机 ABI。

## 接口与范围

projects.export 返回正式对象；artifacts.save 接受 SourceProject；新增 artifacts.read_project，open.describe/read_program 共用模型闭包。artifacts/project.py、codec/publication、projects.py。相对路径、相对 README 构建命令、严格库存文件闭包；read 不执行生成或构建。
规范模型 JSON 以 settings 为唯一数值设置入口，迁移删除重复的顶层 dt/integrator/so3_integrator 投影，同步所有 reader/Graph/部署描述消费方，并版本化拒绝旧的不完整格式；不加入静默兼容解释。

## 验收

导出→保存→删除原缓存→搬迁→新进程 read_project/read_program→CMake 构建原源码成功；不加载原 provider 或重生成。settings/layout/initialization/analysis/execution/optimization 保持语义身份；仅保存库存源码和资源，不收集 build/install/log。版本或闭包损坏清晰报错，不静默 fallback。

## 当前下一步

B 已完成，下一阶段 [[IM-315]] 为 C++ 类型化设置、布局与初始化。B 改动尚未提交；C/D/E 未启动。

## 进展

- 2026-11-16：A 已提交 ef28426。SourceProject/ProjectDescription 已移至 artifacts/project.py，export 返回自身模型闭包；save/read_project 共享角色与库存校验，工程保留目录且排除后续构建输出，README 不再写绝对路径。模型设置统一 settings，模型保存格式 4、工程格式 1。两资源模式的搬迁冷进程恢复、原源码 CMake 数值验收通过；正在完成文档/Graph/示例和格式门禁。

## 交付

SourceProject/ProjectDescription 归 artifacts/project.py，projects 只导出 export。SourceProject 组合工程自身恢复的 ModelProgram、有效工程描述和 Artifact；output_dir/target/build_hint 派生，恢复报告为 None。artifacts.save/read_project 支持完整工程，复用 _copy_closed 原子交付并保留目录层级；库存约束相对路径和角色覆盖，不复制额外 build/install/log，也不改写 README。描述保存有效工程名/库目标/PX4模块、工具与语言要求、资源/浮点方式、执行与优化/Block决策、生成版本和来源目标身份，不包含导出机 ABI。设置统一在 settings，去除顶层及 target 内重复模型字段；保存格式 ModelProgram=4、SourceProject=1，旧模型闭包需从声明重生成。同步用户/开发/API、可运行示例、静态类型契约、Graph 对工程对象与路径的实际 HTTP 消费。

## 证据

提交前置：A 已提交 ef28426（refactor(core): 收敛模型事实与生成决策归属），未推送。B 行为：/tmp/fr-im314-final-source.log 13 passed，覆盖两资源模式保存→删除原工程/缓存→搬迁→新进程无后端/生成器恢复→原源码CMake构建及数值比对、只读恢复、库存排除构建输出、PX4恢复、损坏/版本/身份拒绝和Graph实际HTTP；新增绝对库存路径用例修正后 /tmp/fr-im314-inventory.log 1 passed。/tmp/fr-im314-behavior.log 36 passed（准备、初值、生成事实和历史effects/C++）；/tmp/fr-im314-pipeline.log 56 passed及1个旧dt读取断言失败，断言迁移后已在behavior.log定点通过。/tmp/fr-im314-consumers.log 27 passed；/tmp/fr-im314-examples.log 4 passed；/tmp/fr-im314-doc-tests.log 文档独立Python环境 unittest 12 passed。packages/fly_ruler 的 just _check-python-core/_check-python-std、根 just check-docs 通过；最终架构图调整后 docs 的 _links/_prose 通过（/tmp/fr-im314-final-docs.log）。未运行全量长数值套件、Windows或PX4具体board/toolchain，不将工程恢复视为板卡构建验收。
