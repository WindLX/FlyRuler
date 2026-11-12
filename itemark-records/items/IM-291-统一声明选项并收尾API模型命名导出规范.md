---
id: IM-291
kind: work
group: core
title: 统一声明选项并收尾API模型命名导出规范
status: done
completion_note: 导入规范、API/model私有命名与顶部导出已整理，声明配置收敛为单一BuildOptions/build_options，行为与文档验收完成。
completion_evidence: docs/dev/python-module-conventions.md；packages/fly_ruler/python/fly_ruler_core/api/_build.py；tests/core/test_build_options.py；本记录验收证据。
parent: IM-283
depends_on:
- IM-284
---

## 目标

完成IM-284之后的规范性收尾，不推进IM-285。补充顶层/TYPE_CHECKING/函数内import规范；API/model内部函数与资产编码类型显式私有，所有公开导出置顶并保持真实支持面；合并BuildLimits/PayloadPolicy为fr.BuildOptions及单一fr.build_options入口。

## 验收

- 普通运行依赖默认顶层导入，纯静态依赖用TYPE_CHECKING，运行反射保留必要名字；阶段延迟有真实用途，不以局部import掩盖反向依赖。
- _normalize_default、_externalize、_prepare_interpolator等内部函数和模型引用/初值辅助能力命名明确，不生成辅助API页；公开结果字段/领域契约保留公开名称。
- 一次build固定预算与资产策略，嵌套外部选项作用域与异常恢复正确；活动声明中进入build_options明确拒绝，不暗中改变子树或重置全局预算。
- 默认值、字面量、矩阵与插值资源数值、保存恢复、缓存和已有预算行为正确；保留native资源按需读取。
- 删除旧配置模块/入口，不留兼容shim；同步调用者、示例、用户/开发文档、生成API与IM，只有真实行为测试。

## 当前下一步

本项完成，等待用户审查；IM-285保持todo且本轮不推进。子树继承和ModelSettings路径覆盖仅由独立待设计事项[[IM-292]]追踪，不作为当前架构新增实现前置。

## 进展

已完成：开发规范补充顶层import、TYPE_CHECKING、函数内阶段加载的判断和运行反射/公开重导出约束；去掉api/_values重复的局部PySignal导入。api新增私有实现_build.py，由api入口正式导出BuildOptions/build_options/BuildBudgetError，删除build_limits.py与asset_policy.py。每次build先读取不可变选项，预算传Rust，阈值显式传资产收集器；活动声明内切换拒绝。_normalize_default/_externalize/_prepare_interpolator、_PAYLOADS/_PayloadRef/_PayloadMode等显式私有；model的初值helper归_initial.py并私有命名，描述helper私有，公开导出全部置顶，同包引用统一相对。model.numeric不再保留未导出的同义NumpyArray别名，直接表达NDArray返回类型。直接调用、示例、用户/开发文档及生成API同步，旧配置API无shim。Rust只修正预算错误提示中的旧配置类名并重建扩展。

## 验收证据

2026-11-12：预算/声明/数值资产相关52项通过；新增统一选项与活动子树拒绝2项通过；最终声明+非native数值资产组31项通过；native external_npz与embedded固定资源及独立进程恢复2项通过。扩展release重建后，统一选项与完整声明预算组25项通过；compilation_resources示例实际执行，预算错误与资产归档结果正确。根just check-packages通过（core/std/示例mypy、Rust fmt/clippy、发行验收静态检查），根just check-docs通过（含构建、链接、正文、API/docstring和API漂移）。git diff --check通过。中间门禁发现旧导航链接及contextmanager缺Returns，已修复后重验。证据日志/tmp/fr-buildoptions-*.log；未跑完整test/pre-commit、GPU/设备或ROS2组。
