---
id: IM-150
kind: work
group: workspace
title: 扩充 C++ 语言工程与 ROS 核心概念课程
status: done
completion_note: 新增21篇专题教材、两份学习地图、三份短HTML课和Rust/C++示例；完成范围为教学材料与短练习验证，不表示正式节点功能或学员掌握。
completion_evidence: courses/cpp-http/docs/10-iterators-and-ranges.md至20-value-categories-and-forwarding.md; courses/ros2-model-node/docs/09-graph-and-workspaces.md至18-ecosystem-and-next-projects.md; courses/*/reference/topic-map.md; courses/cpp-http/justfile; 本机与Ubuntu24/GCC13均6项CTest通过，5组Rust示例运行，compiler-lab链接正反例通过，Jazzy lifecycle片段编译运行，课程格式/链接及根check-docs通过。
parent: IM-149
---

## 目标

扩充既有 Rust 导向课程，覆盖用户明确提出的迭代器、泛型、闭包、编译器行为、新语法、智能指针、多线程/多进程/异步和 CMake；补齐 ROS 2 核心概念与工程功能的教程。

## 验收

- 课程内给出分阶段概念地图、实质专题教材、练习与可观察验收、官方来源。
- Rust/C++ 短示例真实构建运行；编译/链接实验与 POSIX 子进程示例独立于正式 SDK。
- ROS 概念教程沿用 Jazzy，保持既有产品边界，明确设备实验未执行。

## 当前下一步

用户先完成初始化与引用短课，预测并运行对应例子；随后按学习地图进入闭包、泛型及ROS执行器专题。设备、PX4与完整服务实验仍由用户逐步实现。

## 进展

初始化与值类别置于泛型前；ROS核心与选修分层。新增教材完成来源核对、格式/本地链接检查，短HTML渲染检查通过。Docker验证复用已有镜像，没有安装软件或修改树莓派。
