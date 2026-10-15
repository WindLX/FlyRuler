---
id: IM-134
kind: fact
group: workspace
title: ROS模型节点分开HTTP管理和ROS周期通信
source: packages/fly_ruler_ros2/docs/spec.md
source_kind: 文档
verification: verified
---

## 事实陈述

ROS模型节点采用标准LifecycleNode作为唯一生命周期状态源，输入和所有写操作走ROS；同进程HTTP仅查询模型描述、标准状态、参数和诊断，Python基础包无需ROS/core，生成通过export依赖复用core；首版取消私有run、单步/reset和内建records，按需使用外部ros2 bag，运行器尚待实现。
