---
id: IM-309
kind: work
group: core
title: 统一core顶层用户入口并迁移下游
status: done
completion_note: 统一core顶层用户入口已完成：直接声明与阶段命名空间并存，std、共享模型和独立下游源码、示例、规范及生成API已迁移。声明统一effect，不新增effects兼容入口；结果和ABI的effects保持不变。真实运行、闭包恢复、无JAX、native/C++与文档检查通过；独立下游使用临时候选环境验收，0.3.1正式依赖/锁待发布后切换。
completion_evidence: python/fly_ruler_core/__init__.py（packages/fly_ruler/下）、tests/core/test_public_entry.py及各下游diff。core smoke首轮138通过，3项因默认入口加载前提变化而更新后定向通过：/tmp/fr-root-smoke.log、/tmp/fr-root-phase-test.log；顶层/无JAX最终3项通过/tmp/fr-root-entry-final-test.log；effect18项通过（/tmp/fr-root-entry-effects-test.log中另1项无JAX探针失败已由上述最终探针修复并复验）。教学源66通过3显式环境跳过/tmp/fr-root-examples-test.log；quad/F16/eVTOL分别5/14/2通过/tmp/fr-root-models-test.log。独立候选GTM14通过、FLEXOP9通过、ROS2 native2通过及CLI3通过：/tmp/fr-root-{gtm,flexop,ros2,ros2-cli}-test.log；临时环境/tmp/fr-root-{gtm,flexop,ros2}-env，候选wheel/tmp/fr-root-candidate-dist。core/std strict及shared模型静态检查通过/tmp/fr-root-{core,std,models}-check.log，GTM16/FLEXOP49文件strict通过/tmp/fr-root-{gtm,flexop}-mypy.log。文档21单测、check（含实际站点构建、294页链接、API缺口0）、API漂移通过/tmp/fr-root-docs-{unit,check,drift}.log；最终prose/tmp/fr-root-final-prose.log。
---

## 目标

将fly_ruler_core作为统一用户入口：声明对象显式顶层重导出，compiler/targets/runtime/artifacts/projects保留阶段命名空间；不增加包装函数或动态导出。迁移共享下游与文档，保持内部职责与现有公开子模块。

## 验收

仅import fly_ruler_core as fr可完成声明、prepare、compile、bind、执行和保存恢复；新旧声明入口可协作，不安装JAX时导入与NumPy执行正常。显式静态__all__，详细API集中在所属公开模块；共享模型、std和教学源按真实行为验收，不新增导出清单/配置文本测试。

## 当前下一步

完成源码和候选验收后，等待用户后续发布0.3.1；发布时提升模型/ROS2依赖下限（FLEXOP精确固定）并刷新独立项目锁与日常环境。当前PyPI0.3.0不包含新顶层声明入口。

## 进展

2026-11-16：用户进一步要求独立下游也先迁移，计划稍后发布0.3.1。已迁移GTM、FLEXOP、ROS2源码及调用示例，独立项目仍保留正式0.3.0依赖/锁和日常环境；仅临时独立环境安装候选wheel验收。FLEXOP迁移细节由其本地事项记录，不复制其内部工作状态。
2026-11-16：core根显式重导出api全部声明对象与compiler/targets/runtime/artifacts/projects模块，不新增函数包装或动态导出。默认导入会加载Rust扩展和NumPy；读取/生成仍不绑定执行提供者，已相应更新阶段隔离行为测试和规范。标准库、共享模型与教学源迁移到统一fr入口；内部声明单测保留api所属入口。声明接口已只有effect，无effects别名；修正文档中的旧effects声明名，运行结果effects与ABI不改。
2026-11-16：API生成器沿实际公开重导出链寻找拥有契约的页面，要求目标名字确实在该页公开，避免根页重复展开或链接到不存在的锚点；全量参考由工具重新生成。同步CONTRIBUTING、模块规范与用户示例。
2026-11-16：ROS2迁移补齐TargetProgram归属artifacts和算子注册提供者归属operators（数学定义仍在model.operators），修复旧CLI验收fixture而不补写未实现的ROS装配功能；native一步结果与独立CLI保存图无提供者导出/工程搬迁/C++执行通过。不运行Docker/colcon或Windows宿主验收。未发布0.3.1、未提交或推送。
