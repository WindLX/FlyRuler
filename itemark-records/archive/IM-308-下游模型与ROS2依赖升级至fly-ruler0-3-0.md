---
id: IM-308
kind: work
group: workspace
title: 下游模型与ROS2依赖升级至fly-ruler0.3.0
status: done
completion_note: 五个模型和ROS2依赖、锁文件与当前依赖说明已更新；FLEXOP使用本地事项追踪。共享模型15项、GTM14项定向行为通过；ROS2安装0.3.0成功，但既有TargetProgram旧接口阻止测试收集，需由ROS2维护者继续迁移。
completion_evidence: models/fr_{quad,f16,evtol,gtm}/pyproject.toml及GTM uv.lock；packages/fly_ruler_ros2/pyproject.toml、uv.lock；/tmp/fr030-deps-shared-test.log、/tmp/fr030-deps-gtm-test.log、/tmp/fr030-deps-ros2-test.log；根uv lock --check和各仓git diff --check通过。
---

## 目标

将quad、F16、eVTOL、GTM和ROS2的fly-ruler依赖下限提升到0.3.0，包含相关extras，保留共享workspace与独立PyPI环境边界；FLEXOP独立事项见其本地Itemark。

## 验收

依赖声明和锁文件一致，独立项目使用已发布0.3.0；模型定向行为验收，ROS2尝试真实native验收并准确记录既有接口问题；不覆盖ROS2并行修改，不提交或推送。

## 当前下一步

后续已迁移顶层接口并切换正式PyPI0.3.1，ROS2的TargetProgram与算子提供者归属已修复，native/CLI定向验收通过，详见IM-309与IM-311。

## 进展

2026-11-14：更新三个共享模型的基础/JAX/CUDA依赖为>=0.3.0，保留workspace来源，uv lock和uv lock --check通过；共享锁无额外内容变化。GTM基础/extras>=0.3.0，独立官方PyPI锁与环境升级0.2.0→0.3.0，同步README、AGENTS及验证文档；tests/test_system.py的14个行为测试通过。共享quad rotor、F16 LEF与eVTOL system共15个行为测试通过。ROS2仅更新export extra>=0.3.0及说明、官方PyPI锁与环境，保留基础观测安装不依赖core；tests/project/test_native.py收集失败，tests/conftest.py仍从model.program导入已删除的TargetProgram，业务代码未改。证据/tmp/fr030-deps-{root,gtm,ros2}-lock.log、/tmp/fr030-deps-{gtm,ros2}-sync.log、/tmp/fr030-deps-{shared,gtm,ros2}-test.log。
