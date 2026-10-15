---
id: IM-149
kind: work
group: workspace
title: 建立 Rust 导向的 ROS 与现代 C++ 独立课程
status: done
completion_note: 课程文件、构建骨架、Rust 对照和短示例已交付；完成范围是教学材料，不表示用户掌握或正式 SDK 功能完成。
completion_evidence: courses/README.md; courses/ros2-model-node/; courses/cpp-http/; Jazzy Docker native/colcon/graph 实测; C++与Rust短示例及Asio GET客户端实测
parent: IM-133
---

## 目标

建立独立 courses 教学区，以用户的 Rust 经验讲解 C++ 与 ROS 2。分别提供 core native → ROS 节点 → Docker → ARM64/树莓派闭环，以及现代 C++ HTTP server/client 的分阶段教程、短示例与构建配置，业务由用户练习实现。

## 验收

- 两门课程具有 README、任务与资源、Rust 对照、短 HTML 课、示例和 justfile。
- 示例调用已有 core native，不复制模型算法；课程练习在独立 work/，不进入 SDK 发行。
- 验证 C++/Rust 短示例、Jazzy 本机包构建及节点发现；跨架构与设备步骤明确标为未执行。

## 当前下一步

教程已交付；用户从 ROS 第 1 章真实 native 单步或 HTTP 第 1 章所有权对照开始练习。实际模型节点、控制器与完整 HTTP 服务由用户逐步实现，SDK 切片状态不因此改变。

## 进展

Jazzy Docker 中 native 一步得到 0.00199900033325，bootstrap ROS 包完成 colcon 构建/安装及 rclpy 图发现。C++/Rust 所有权与结果类型示例编译运行，Asio 协程 GET 客户端通过本机 HTTP fixture。两份 HTML 已渲染检查。完整交叉镜像、ARM64 运行、树莓派环境安装和完整闭环尚未执行。
- 2026-10-10：收尾验证：两门课程 just --list/check 通过；35 个 Markdown/HTML/CSS/JS 源文件格式及本地链接检查通过；根 just check-docs 全部通过（构建有既有大 chunk 提示）。courses/AGENTS.md 18 行，人工核对条目语法与上级边界。第一课浏览器打开请求已排队。
