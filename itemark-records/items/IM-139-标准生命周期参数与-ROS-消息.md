---
id: IM-139
kind: work
group: workspace
title: 标准生命周期参数与 ROS 消息
status: todo
completion_note: ''
completion_evidence: ''
parent: IM-133
depends_on:
- IM-137
---

## 目标

实现首版规格中第 03 个纵向切片：标准生命周期参数与 ROS 消息。完整行为以 packages/fly_ruler_ros2/docs/spec.md 为准。

## 验收

- [ ] 真实 LifecycleNode 经 configure/activate/deactivate/cleanup 控制推进和保留状态；初值/参数状态限制与非法值原子拒绝；标准 launch 和通用 topics 可被普通 ROS 控制器使用。
- [ ] 对应 SDK/CLI 或 ROS 公共接口验收通过，更新 examples 与 docs；配置搭建按教程手工验收，不机械添加 TDD。
- [ ] 明确区分 green、待实现 red 与环境未满足；不以 skip/xfail 代替验收。

## 依赖

父事项：IM-133。阻塞项：IM-137。依赖按真实交付前置，不因文档排列增加依赖。

## 测试与教程

测试组：runtime。教程：packages/fly_ruler_ros2/docs/tutorials/03-lifecycle-parameters-topics.md。入口和选择器见教程；一次只实现其中一个 red 行为再进入下一行为。

## 实现练习

用户编写业务代码，助手提供测试与讲解；完成后按规范/规格两轴评审。不创建分支、提交或推送。

## 讨论

2026-11-17：用户提出按空间配置初值/运行输入及发布选择、构建期/运行期配置和模板节点多模型隔离。建议将初值x/xd、p、u和通信投影分别建模；通信投影在configure形成固定布局，Active期间不热切换；拟议方案需用户确认，不能把现有initial_state合并向量、全量Feedback以及文档旧model_info.json说法当作已实现事实。C++同进程多模型实测冲突另建core工单，本轮不实现。
