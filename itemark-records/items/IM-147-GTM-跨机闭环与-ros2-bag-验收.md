---
id: IM-147
kind: work
group: workspace
title: GTM 跨机闭环与 ros2 bag 验收
status: todo
completion_note: ''
completion_evidence: ''
parent: IM-133
depends_on:
- IM-141
- IM-142
- IM-144
- IM-145
- IM-146
---

## 目标

实现首版规格中第 11 个纵向切片：GTM 跨机闭环与 ros2 bag 验收。完整行为以 packages/fly_ruler_ros2/docs/spec.md 为准。

## 验收

- [ ] 小模型先行、GTM 500Hz 对象与 100Hz 标准 ROS 控制器跨机测量；数值/输入/超时统计及按需 bag 开销分开报告；bag 不等价全 tick 原始记录；不写 records/Proto adapter。
- [ ] 对应 SDK/CLI 或 ROS 公共接口验收通过，更新 examples 与 docs；配置搭建按教程手工验收，不机械添加 TDD。
- [ ] 明确区分 green、待实现 red 与环境未满足；不以 skip/xfail 代替验收。

## 依赖

父事项：IM-133。阻塞项：IM-141, IM-142, IM-144, IM-145, IM-146。依赖按真实交付前置，不因文档排列增加依赖。

## 测试与教程

测试组：device。教程：packages/fly_ruler_ros2/docs/tutorials/11-gtm-and-bag.md。入口和选择器见教程；一次只实现其中一个 red 行为再进入下一行为。

## 实现练习

用户编写业务代码，助手提供测试与讲解；完成后按规范/规格两轴评审。不创建分支、提交或推送。
