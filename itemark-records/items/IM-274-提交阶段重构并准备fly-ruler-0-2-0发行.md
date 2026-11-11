---
id: IM-274
kind: work
group: workspace
title: 提交阶段重构并准备fly-ruler 0.2.0发行
status: in_progress
completion_note: ''
completion_evidence: ''
---

## 目标

提交当前主仓与GTM更改，执行pre-commit，准备fly-ruler v0.2.0本地发行提交。按用户追加要求不处理ROS2仓。不推送、不打发布tag、不上传。

## 验收

- 通过唯一版本入口同步0.2.0，刷新锁文件、发行说明并通过版本校验。
- 主仓与GTM更改在实际所属仓提交；ROS2保持原状。
- 执行根pre-commit，修复影响本次候选的真实失败并记录结果。
- GTM当前迁移先提交；正式0.2.0上线后再切换公开发行依赖和独立锁文件。

## 当前下一步

同步发行说明和版本后提交各仓，运行完整门禁与候选包验收。

## 进展

用户授权提交全部更改并准备v0.2.0；发布与推送未授权。GTM发布版依赖切换条件为fly-ruler 0.2.0已正式可安装。
- 2026-11-11：已通过just set-version同步6处来源到0.2.0并刷新uv/Cargo与两个前端锁文件。GTM提交32ba4b4；主仓提交56af489，包含阶段重构、IM262修复、文档与发行说明。ROS2按用户追加要求不处理。根just pre-commit正在执行；正式发布后GTM依赖切换另由IM-275跟踪。
- 2026-11-11：首轮完整pre-commit在core/std发现11项失败，705项已通过后主动中断以避免继续耗时。定位为子进程脚本旧导入、旧格式化日志断言，以及native目标读取遗漏必需denormal_mode校验；缺少规范策略的真实保存物已复现被错误接受。正在修复后先跑失败项，再以fail-fast执行完整门禁；不恢复旧API、不删除数值验收。
- 2026-11-11：已修复首轮11项失败，窄回归11项全部通过（71.42秒），另补查并修正observe新进程脚本遗漏runtime导入。修复提交9a82ba0；完整pre-commit已用fail-fast重新启动（成功时仍执行全部用例）。本机0.2.0 wheel已构建，正在隔离安装验收；GTM在临时独立环境安装该wheel并执行自身pre-commit，日常环境及正式依赖/锁未改。
- 2026-11-11：GTM在临时独立环境使用本机fly-ruler 0.2.0 wheel，完整just pre-commit通过；日常GTM环境与uv.lock保持发行前状态。0.2.0本机wheel与sdist均构建，verify_sdist及verify_wheel --profile local --python 3.12 --installer uv通过，包含三后端、native、保存搬迁、新进程恢复、C++工程和Graph/Plot。该linux_x86_64 wheel仅用于本机验收，不替代manylinux 2.28及其他平台的正式发行构建。
- 2026-11-11：第二轮完整pytest在1025项通过后发现裁切告警遗漏，属于真实行为回归。恢复仅冷生成时的裁切告警；将纯计划裁切报告归入model/description，编译与运行共享同一统计，避免编译导入执行层。自定义后端测试改为显式runtime_factory。裁切契约/生命周期11项全部通过（58.28秒），core严格检查通过，API已重生成。接续运行test_pruning_lifecycle之后的全部core与std文件，再执行pre-commit其余release/examples/models/toolkit/docs/ci分组；已完成的1025项数值验收不重复编译。
- 2026-11-11：余下core/std分组1186项通过，唯一失败为四阶cubic验收仍访问生成图已删除的numeric适配器。已改为直接调用生成的CasADi符号入口，完整四阶C生成/编译、native及搬迁新进程数值验收通过（1项，87.95秒）。累计2223项core/std均有通过证据（首段1025、裁切11、尾段1186及修复1），不重复已通过的native编译。发行工具44项通过，示例与模型/工具/文档/CI分组继续执行。
