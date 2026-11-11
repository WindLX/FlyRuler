---
id: IM-269
kind: work
group: workspace
title: 迁移阶段interface与独立安装消费者
status: done
completion_note: 实际下游均迁至阶段入口；ROS2 CLI直接read_target→export，不再绑定运行实例，GTM辅助初值核只在调用方显式生成。实际candidate wheel通过隔离安装消费；未改变独立项目日常环境或正式版本/锁。
completion_evidence: 三个共享模型53+27+6通过；GTM候选wheel冻结轨迹16通过23.84s、JAX初始化2通过20.23s、独立strict mypy46文件通过；ROS2候选wheel project14通过6.48s，新增独立CLI删声明/provider并阻断runtime后搬迁CMake输出6通过2.37s，无core帮助与依赖错误路径1通过.14s，独立lint/format/mypy38文件通过；生成脚手架7测试与inspect/simulate100步通过；标准examples63通过3个既有显式环境skip。证据tests/core/test_program_pipeline.py、models/fr_gtm/tests/test_backends.py及test_init_jax.py、packages/fly_ruler_ros2/tests/project/test_cli_native.py、/tmp/stage-d-*-behavior.txt和stage-d-gtm-*.txt。SDK/PX4/viz无实际引用旧入口，不制造业务改动；正式最低版本待发布，Windows/ROS/PX4/硬件显式验收不在本Linux轮执行。
parent: IM-264
depends_on:
- IM-268
---

## 目标

在各阶段直接调用者已同步的基础上，完成全工作区规范入口、CLI、教学、脚手架与独立安装验收。

正式设计：docs/dev/components/core/17-stage-pipeline-design.md。

## 验收

- [x] std环境/配平/线化/Recorder、Graph/Plot、四模型、ROS2、示例/benchmark/脚手架与typing不再依赖旧路径或artifacts.load_runtime。
- [x] ROS2已存Casadi目标走read_target→export而非bind→target_program；删除原provider/声明模块后独立CLI导出、搬迁、CMake数值正确。
- [x] Graph纯读与Plot记录呈现保持，native batch/JAX向量化、模型冻结轨迹与变量路径/形状/时间戳保持；不改手写ROS节点业务。
- [x] 实际core/ROS2候选wheel在隔离安装后可读/绑定/导出，正式最低发行版本待既有发布操作确定，不伪称未发布包已兼容PyPI。
- [x] PX4/proto/stick/viz按真实引用处理，独立仓/环境与硬件/Godot/MSVC/PX4条件如实记录，不制造改动或新skip。

## 阶段 interface 与责任

各阶段自己完成直接caller；此任务负责最后全链盘点与消费者实际消费，不是把前置红灯延后修。SDK与模型按实际所属仓修改。

## 修改与下游范围

core/std examples与tests、四模型/GTM独立环境、ROS2、模型scaffold、docs生成器与公开类型导入；前端ADR职责不变。

## 当前下一步

交付IM-270最终源码、文档与门禁核对；配套发布另行确定最低发行版本。

## 进展

2026-11-11：已形成详细设计与验收契约，本项待实施；本轮仅设计，不移动、删除或修改业务实现。
- 2026-11-11：已迁移std、三共享模型/GTM、ROS2、教学/benchmark/release脚本与模型脚手架。独立临时环境安装实际core/ROS2/GTM wheel，不改GTM/ROS2日常环境或正式依赖/锁。ROS2 project14通过6.48s；新增独立CLI删除声明与provider并阻断runtime导入后导出，移除保存源并搬迁工程，真实CMake输出6通过2.37s。GTM冻结轨迹跨NumPy/CasADi/native/JAX16通过23.84s；其辅助Initializer的生成目标选择已从runtime backend factory解耦，正在补JAX初始化验证。三个共享模型53+27+6通过；门禁与最后静态修复收尾。

## 历史进展
