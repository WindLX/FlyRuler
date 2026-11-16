---
id: IM-317
kind: work
group: core
title: E 迁移ROS2和下游并完成端到端验收
status: in_progress
completion_note: ''
completion_evidence: ''
parent: IM-312
depends_on:
- IM-316
---

## 目标

ROS2 节点从新生成 C++ 库读取模型 dt、布局与初值，移除重复数值设置；Python/std/共享模型/独立 GTM、FLEXOP/文档示例迁移公开布局与生成报告入口。业务节点实现继续遵循用户手动学习边界，解释并验证用户实现，不代写完整节点。

## 接口与范围

重新生成 ROS2 学习工程；更新生成指南、用户/开发/API 文档、可运行示例。独立下游只用临时候选独立环境做迁移验收，不擅改日常已发布 SDK 环境、版本或锁文件。IM-137 的学习状态单独保留，不以 core 接口完成代替 ROS2 行为通过。

## 验收

候选 core 在下游真实模型准备/生成/恢复和数值调用通过；ROS2 消费生成设置/初值路径清晰，用户可按独立命令构建并观察节点。运行适用静态/行为/文档门禁，明确平台与环境缺口；不自动发布/提交/启动 Docker 或设备。

## 当前下一步

先按当前生成器重导出学习native（清理前的已生成文件不自动升级）。用户修正model_node.cpp的Qos为QoS，embedded模型直接构造后initialize；数值入口直接传std::array，不再传.data()，从settings().dt派生timer和simulation_time。步骤在本仓docs/cpp-ros2-layout.md。用户完成后再复测colcon与10步轨迹；本轮未改手写节点、未提交ROS2，E保持进行中。

## 进展

2026-11-16：D 已提交 bf01912。独立临时环境 /tmp/fr-im317-env 安装本地候选 core、GTM、FLEXOP、ROS2 export；未修改任何下游日常环境、正式依赖或锁文件。GTM init/trim 和相关测试、FLEXOP sensor/FM 测试的旧 model.description.VariableInfo 引用迁为公开 model.VariableInfo；FLEXOP Block 决策验收改读 description.block_decisions，本地状态见 models/fr_flexop 的 IM-45。
2026-11-16：GTM 25状态、FLEXOP LPV 680状态均完成实际 SourceProject 导出/保存搬迁/恢复、从 program 再生成和 CasADi flow 对拍；两者搬迁后的 C++ 工程用真实 CMake 构建、运行 flow 与 Python 比对通过。证据脚本 /tmp/fr-im317-model-project.py、/tmp/fr-im317-cpp-project.py；日志 /tmp/fr-im317-{gtm,flexop}-{project,cpp}.log。GTM 物理初值/布局/嵌套实例与系统有限性回归通过，FLEXOP 三类模型缓存真实响应、两种覆盖真实响应通过。
2026-11-16：ROS2 新增 examples/export_learning_native.py，仅复用原一阶声明生成嵌入资源的 native 工程，不覆盖外层包。旧 native 备份至本仓 build/im317/native-before；新 SourceProject 已保存到 ros2_ws/src/integrator_model/native。实际 smoke、带路径读写/默认gain/设置查询/discrete/flow 消费者通过：dt=.02、gain=.5，x=2/u=2 的一步为2.0199003325，h=.0037流为2.0036965796095654。
2026-11-16：ROS2 无ROS工程测试16项通过（包含真实CMake/CLI/初始化与flow）；修正测试对 CasADi 列向量与 C++ 扁平形状的比较，实际恢复 SourceProject 后核对模型事实与入口；SDK类型签名仅更新为 TargetProgram[object]，不改业务实现。受影响Python Ruff/format/mypy通过。共享quad/F16/eVTOL窄行为回归、std loader/graph 51项通过，根 check-models/check-docs通过。
2026-11-16：复用已经运行的 fly_ruler_ros2-dev-1 容器，在 /tmp/fr-im317-{build,install,log} 隔离构建；colcon明确失败于用户源码46行 rclcpp::Qos，不存在该类型，编译器建议 QoS。没有启动/重启容器、改写节点或冒充ROS运行通过；日志 /tmp/fr-im317-colcon.log。文档补齐逐步接入 dt/initialize/路径/flow 与重生成入口，等待用户完成节点迁移。
2026-11-17：发行0.3.2后ROS2依赖声明、uv.lock与独立环境已切换官方SDK0.3.2，仅本地更新、不提交；tests/project/test_native.py及test_cli_native.py共5项通过，含真实C++步长/初始化/discrete/flow与CLI。另执行tests/client发现11项均因现有NodeClient观测/CLI未实现（NotImplementedError）失败，属用户后续功能实现，不纳入core发行；日志/tmp/fr-release-032/ros2-native-test.log与ros2-client-test.log。
