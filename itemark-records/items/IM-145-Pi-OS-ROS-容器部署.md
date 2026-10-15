---
id: IM-145
kind: work
group: workspace
title: Pi OS ROS 容器部署
status: todo
completion_note: ''
completion_evidence: ''
parent: IM-133
depends_on:
- IM-142
- IM-143
---

## 目标

实现首版规格中第 09 个纵向切片：Pi OS ROS 容器部署。完整行为以 packages/fly_ruler_ros2/docs/spec.md 为准。

## 验收

- [ ] 已有 Docker 的 ARM64 设备使用匹配 Ubuntu/Jazzy 运行镜像，部署并从 ROS launch 运行；跨机通信和挂载资源可验；环境搭建仅教程/手工验收。
- [ ] 对应 SDK/CLI 或 ROS 公共接口验收通过，更新 examples 与 docs；配置搭建按教程手工验收，不机械添加 TDD。
- [ ] 明确区分 green、待实现 red 与环境未满足；不以 skip/xfail 代替验收。

## 依赖

父事项：IM-133。阻塞项：IM-142, IM-143。依赖按真实交付前置，不因文档排列增加依赖。

## 测试与教程

测试组：device。教程：packages/fly_ruler_ros2/docs/tutorials/09-pi-container.md。入口和选择器见教程；一次只实现其中一个 red 行为再进入下一行为。

## 实现练习

用户编写业务代码，助手提供测试与讲解；完成后按规范/规格两轴评审。不创建分支、提交或推送。
