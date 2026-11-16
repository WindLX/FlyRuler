---
id: IM-315
kind: work
group: core
title: C 为C++提供统一模型设置布局与初始化接口
status: todo
completion_note: ''
completion_evidence: ''
parent: IM-312
depends_on:
- IM-314
---

## 目标

生成 C++17 的 settings/layout/execution/generation 只读接口；完整 ModelSettings 由已编译库提供，保留 N_X 等编译期维度。按空间+完整路径查变量；包含单位、逻辑类型、形状、偏移、流形和状态/切空间配对。轻量 buffer view 支持数组/指针和长度检查，无额外矩阵框架。

## 接口与范围

CasADi 项目生成器、cpp_project 模板、统一模型描述投影。initialize(x,xd,p) 与分空间初始化复用 program.initialization 及资产资源，不把大默认值扩为巨大 C++ 字面量；实例工作区在构造时分配，计算调用不解析 JSON/加载资源/隐式推进时间。

## 验收

真实 CMake 编译程序查询 dt/integrator/SO3/layout，并和 Python 比对；矩阵行优先、非零默认值、缺省零、空空间、external/embedded 资源初始化一致。不存在变量/长度不符显式失败。两个实例互不污染。用户/开发/API 及 C++ 示例同步。

## 当前下一步

前置 [[IM-314]] 已完成。下一步从正式 SourceProject.program/description 生成 C++17 settings/layout/execution/generation 和统一初始化接口；本轮未启动。
