---
id: IM-363
kind: work
group: core
title: 向 C++ 工程和 Graph 检视面板交付诊断目录
status: done
completion_note: C++ Project 提供 Model::effect_catalog() 静态只读查询；Graph 复用拓扑快照，在右侧按当前作用域和组显示保留/裁切状态、公开路径及可用元数据。
completion_evidence: C++ 契约 11 项、Graph 前端 40 项、Playwright 11 项通过；同一浏览器使用的 C++ 工程经独立编译运行返回 5 条目录项和 3 个可读诊断。已检查右侧实际截图，Graph 生产资源已构建并随本地包可用；check-packages、check-toolkit、check-docs 通过。
---

## 目标

将 [[IM-362]] 诊断目录交付给 C++ Project 和 Graph。C++ 增加静态只读查询，Graph 在右侧按作用域区分已保留和已裁切；共用源目录，不改数值 ABI 或拓扑。

## 验收

实际编译运行 C++ 消费者，核对部分裁切、全关、空目录和旧产物；同一按组裁切产物在真实浏览器验证右侧分组、公开路径、作用域与缺省语义；同步用户文档。

## 当前下一步

本项已完成；已有 C++ 工程需要重新导出以获得静态查询。

## 进展

C++ 覆盖部分保留、全关、空目录和旧产物；浏览器覆盖根/子系统/Block/Effect、分组未知和无裁切假节点。
