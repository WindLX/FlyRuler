---
id: IM-355
kind: work
group: docs
title: 恢复模型与集成手册直达入口和 ROS 2 章节
status: done
completion_note: 七本手册从顶栏直接进入；三个集成也可从首页进入。原手册地址与子仓章节保持不变，ROS 2 新增五章。
completion_evidence: docs/.vitepress/navigation/reader.mts、manuals.mts；docs/guide/components/ros2/；docs/scripts/check_links.ts。just check-docs 通过。fr-docs 的桌面与 375px 浏览器实测：顶栏、首页直达、当前栏目和章节跳转正常。Ubuntu 24.04/Jazzy amd64 真实生成、colcon 构建、本地搬迁、激活、HTTP 查询和 ROS 录包成功：tick=43 对应 0.86 s，读到输入版本 1/22 和非零位置；bag 收到指令、反馈、布局。
---

## 目标

模型和外部集成可直接从全站导航进入；ROS 2 读者能从模型走到运行中的节点。

## 验收

保留已有手册 URL、章节正本和独立目录；首页、顶栏和相关任务页能进入相应手册。真实验证一阶模型生成、构建、激活、收发与记录，核对桌面和移动端导航及离线站点。

## 当前下一步

本次迁移已完成。SSH、ARM64 和目标设备实时性不在本地运行验证范围。
