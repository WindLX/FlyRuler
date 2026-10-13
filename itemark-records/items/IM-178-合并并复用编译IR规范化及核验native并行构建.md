---
id: IM-178
kind: work
group: core
title: 合并并复用编译IR规范化及核验native并行构建
status: done
completion_note: 已合并单轮IR规范化并在一次compile内复用，保持内容键、schema与数值行为；补齐四后端四策略回归、阶段计时和文档，完成三轮前后及native两任务构建测量。
completion_evidence: packages/fly_ruler/python/fly_ruler_core/artifacts/store.py; packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py; packages/fly_ruler/tests/core/test_compiler_artifacts.py; packages/fly_ruler/benchmarks/compilation/2026-10-13.json; docs/dev/components/core/03-compile-plan.md; 四项根check通过，Rust218/Python1220+4skip+2subtests/examples50+3skip/RL28/模型203/文档19+图示+20脚本通过
---

## 目标

落实用户确认的第一批编译优化：单轮规范化并在一次compile内复用IR；保留load路径，实测native两个并行任务。不扩展任意CMake参数接口、Block增量编译或下一批构图优化。

## 验收

内容键、payload、会话ID规范化、inspection、缓存失效和四种缓存策略保持一致；真实GTM cubic各后端冷/热/load至少三次取中位数，native串行/两任务构建记录实际命令；运行窄回归、适用分组测试与四项根check。

## 当前下一步

本批已完成并留在main工作区供审阅。后续源码分析复用、融合构图优化及完整CMake参数接口不在本批范围；未运行SDK、Godot、HITL或跨平台构建。

## 进展

2026-10-13：用户授权实施；已确认目标代码无既有修改。保留ROS2等并行改动；不创建分支、不提交、不推送。优化前Python内核快照存于忽略目录build/compile-acceleration/before。
2026-10-13：新增回归先捕获缓存路径两次完整IR规范化，修复后artifact/cubic/native窄回归通过；core两文件strict mypy和ruff通过。新增cache_lookup/inspection耗时事件，保留既有内容键与artifact schema。首组NumPy冷15.73→8.10s、热12.55→3.87s，测量未结束不作为最终中位数。
2026-10-13：按用户要求从feat/studio-ide-workbench切换到main；核对29个修改/未跟踪文件内容与暂存patch一致。两分支编译内核、模型、相关文档、justfile相同，继续原测量与包/模型验证；toolkit在main重新检查。native单核绑定下的两个任务仅作调度对照，真正并行收益另用CPU12/14两个物理核测CMake构建。
2026-10-13：main上四项根check全部通过；API仅两页源码行号由just api同步。test-packages通过：Rust218、Python1220/4skip/2subtests、examples50/3skip、RL28；test-models203通过。两物理核CMake交替三轮构建：单任务中位8.054s、两任务5.447s。文档运行门禁首次在graph页面Mermaid超时，待站点构建完成后串行复核；源码前后性能对照仍在收尾。
2026-10-13：三轮对照及CMake两物理核测量完成，30组有效前后记录（每组cold/warm/load）持久化于packages/fly_ruler/benchmarks/compilation/2026-10-13.json。单核两个任务的调度对照仅保留在忽略目录，不作为并行收益证据。最终docs运行门禁串行复核通过：19工具单测、图示和20教学脚本；此前Mermaid超时未计为通过。四项根check、test-packages、test-models及文档运行门禁均通过。无分支创建、无提交、无推送。

## 历史进展
