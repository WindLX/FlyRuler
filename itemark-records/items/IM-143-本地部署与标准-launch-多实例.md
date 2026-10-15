---
id: IM-143
kind: work
group: workspace
title: 本地部署与标准 launch 多实例
status: todo
completion_note: ''
completion_evidence: ''
parent: IM-133
depends_on:
- IM-138
- IM-139
---

## 目标

实现首版规格中第 07 个纵向切片：本地部署与标准 launch 多实例。完整行为以 packages/fly_ruler_ros2/docs/spec.md 为准。

## 验收

- [ ] 部署已有成果不启动，launch 独立运行；用户文件保护、namespace 与 HTTP 地址隔离，两个节点实际互不串扰；不私有守护。
- [ ] 对应 SDK/CLI 或 ROS 公共接口验收通过，更新 examples 与 docs；配置搭建按教程手工验收，不机械添加 TDD。
- [ ] 明确区分 green、待实现 red 与环境未满足；不以 skip/xfail 代替验收。

## 依赖

父事项：IM-133。阻塞项：IM-138, IM-139。依赖按真实交付前置，不因文档排列增加依赖。

## 测试与教程

测试组：delivery runtime。教程：packages/fly_ruler_ros2/docs/tutorials/07-local-deploy-launch.md。入口和选择器见教程；一次只实现其中一个 red 行为再进入下一行为。

## 实现练习

用户编写业务代码，助手提供测试与讲解；完成后按规范/规格两轴评审。不创建分支、提交或推送。
