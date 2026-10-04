---
id: IM-118
kind: work
group: core
title: 核验Jacobian依赖节点语义并补充用户说明
status: done
completion_note: GTM报错符合按实际物理节点求导的合同，无需修改Jacobian算法；更正子系统输入不参与及常量折叠的误判，用户/开发说明与生成API同步。
completion_evidence: packages/fly_ruler/tests/core/test_system_jacobian.py：21 passed；core ruff/strict mypy通过；just api与最终just check-docs/API drift通过。
---

## 目标

区分Jacobian的依赖节点合同、旁路拼接与输入端口；复现并补充用户/开发文档和回归。

## 验收

独立最小模型验证实际端口导数、数值相同的旁路表达式拒绝、子系统输入参与求导；文档与生成API通过门禁。

## 当前下一步

本次核验与文档补充已完成。

## 进展

- 2026-10-04：最小公开声明复现：实际source输出的直接导出查询成功；旁路拼接导出及其切片查询报jacobian_no_dependency；同一临时切片同时connect/export仍失败。builder.rs的connect和system_output各自auto_expr_block，不是常量折叠。块/子系统输入均可求导（新增测试与既有nested测试）。新增4例后test_system_jacobian.py 21 passed；core ruff/strict mypy通过。用户教程、开发原理、API docstring同步并just api生成；不改Jacobian算法。
- 2026-10-04：文档门禁首轮因新增段落与原列表之间空行格式失败，调整列表结构并prettier后最终just check-docs及API drift通过；临时探针已清理，行为覆盖留在正式回归测试。本次未提交。

## 历史进展
