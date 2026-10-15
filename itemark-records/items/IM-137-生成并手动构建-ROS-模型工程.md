---
id: IM-137
kind: work
group: workspace
title: 生成并手动构建 ROS 模型工程
status: todo
completion_note: ''
completion_evidence: ''
parent: IM-133
depends_on: ''
---

## 目标

实现首版规格中第 01 个纵向切片：生成并手动构建 ROS 模型工程。完整行为以 packages/fly_ruler_ros2/docs/spec.md 为准。

## 验收

- [ ] 保留现有 core/native 数值与路径契约；真实 colcon 识别 ament_cmake 包、构建库并安装 ament index；CLI 从 core artifact 生成同样工程。
- [ ] 对应 SDK/CLI 或 ROS 公共接口验收通过，更新 examples 与 docs；配置搭建按教程手工验收，不机械添加 TDD。
- [ ] 明确区分 green、待实现 red 与环境未满足；不以 skip/xfail 代替验收。

## 依赖

父事项：IM-133。阻塞项：无，可开始。依赖按真实交付前置，不因文档排列增加依赖。

## 测试与教程

测试组：project ros2。教程：packages/fly_ruler_ros2/docs/tutorials/01-generate-and-colcon.md。入口和选择器见教程；一次只实现其中一个 red 行为再进入下一行为。

## 实现练习

用户编写业务代码，助手提供测试与讲解；完成后按规范/规格两轴评审。不创建分支、提交或推送。

## 进展

按用户建议将现有generate_project实现从project.py迁入delivery.py，与build/deploy/deliver统一公开入口；删除旧模块，包顶层直接导出同一函数。测试/示例/文档路径与导入同步，core延后至调用生成时加载，未改变用户路径/导出业务逻辑。project12passed、静态check、57项收集通过；关闭site-packages可导入delivery/client且未加载core。
