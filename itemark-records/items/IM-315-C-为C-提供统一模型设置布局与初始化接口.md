---
id: IM-315
kind: work
group: core
title: C 为C++提供统一模型设置布局与初始化接口
status: done
completion_note: C++17 统一模型事实、带长度缓冲区与显式默认值初始化已交付；保留原裸指针数值调用条件，未推进 D 的 flow。
completion_evidence: tests/core/test_cpp_model_contract.py 六项真实 CMake 行为验收通过；test_source_project.py 与 codegen/test_project_export.py 合计17项回归通过；just _check-python-core、just _check-release、根 just check-docs 通过。实现位于 codegen/casadi/_project_model.py、cpp_project 模板及 native_resources.py，用户与开发文档同步。PX4 仅宿主验证共享模型包装，未做板级构建；未做 Windows 核验或 ROS2 运行。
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

C 已完成，保留未提交更改供下一次阶段提交；下一阶段为 IM-316，等待用户启动，不在本轮实现 flow。

## 进展

- 2026-11-16：B 已提交为 02f4f65。C++ settings/layout/execution/generation、带长度视图与初始化已落地，初值共享 native 资源存储，CasADi 工作区移入私有 Impl。LoadDefaults 构造入口显式加载初值；未使用初始化新能力时，不为原裸指针调用新增仅初值侧文件依赖。
- 2026-11-16：实际编译发现默认 PX4 模块名会覆盖 flyruler_model.cpp，入口改为 <module>_main.cpp；WRAPPER_SOURCE 仍保留 PX4 模块入口角色。外部/嵌入资源、PX4 共享包装、空模型、大初值和移除初值资源后的原指针调用共六项实际 CMake 验收通过；元数据与 Python 对齐，正常查询/初始化/数值调用零新增分配，实例独立。
- 2026-11-16：17项源码工程恢复/搬迁/编译及导出回归通过；core Ruff/format/strict mypy、发行验收代码检查和根文档构建/链接/API/docstring/漂移门禁通过。文档和生成工程示例同步使用 settings().dt 与显式初始化。
