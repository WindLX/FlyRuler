---
id: IM-340
kind: work
group: workspace
title: ROS 2 项目追踪迁移入口
status: done
completion_note: 独立配置、记录及追踪移至 ROS 2 子仓。
completion_evidence: packages/fly_ruler_ros2/itemark.toml；packages/fly_ruler_ros2/itemark-records/README.md
---

## 目标

将 ROS 2 项目追踪迁到其独立 Git 仓，不在工作区重复维护状态。

## 验收

ROS 2 项目从其根目录查询；迁移项保留编号，工作区跨项目记录不建立本地关系。
