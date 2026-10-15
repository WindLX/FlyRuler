---
id: IM-140
kind: work
group: workspace
title: 轻量只读 HTTP client 与 CLI
status: todo
completion_note: ''
completion_evidence: ''
parent: IM-133
depends_on:
- IM-139
---

## 目标

实现首版规格中第 04 个纵向切片：轻量只读 HTTP client 与 CLI。完整行为以 packages/fly_ruler_ros2/docs/spec.md 为准。

## 验收

- [ ] 真实节点只提供描述、标准状态、参数与诊断查询；同步 Python client 有超时和明确返回类型，Typer CLI 同义；无 ROS/core 的基础安装可观测，写请求被拒绝。
- [ ] 对应 SDK/CLI 或 ROS 公共接口验收通过，更新 examples 与 docs；配置搭建按教程手工验收，不机械添加 TDD。
- [ ] 明确区分 green、待实现 red 与环境未满足；不以 skip/xfail 代替验收。

## 依赖

父事项：IM-133。阻塞项：IM-139。依赖按真实交付前置，不因文档排列增加依赖。

## 测试与教程

测试组：client runtime release。教程：packages/fly_ruler_ros2/docs/tutorials/04-read-only-http.md。入口和选择器见教程；一次只实现其中一个 red 行为再进入下一行为。

## 实现练习

用户编写业务代码，助手提供测试与讲解；完成后按规范/规格两轴评审。不创建分支、提交或推送。
