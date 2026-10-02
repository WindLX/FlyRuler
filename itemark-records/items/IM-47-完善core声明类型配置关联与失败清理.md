---
id: IM-47
kind: work
group: core
title: 完善core声明类型配置关联与失败清理
status: done
completion_note: 完成明确根/嵌套构造、ParamSpec配置关联及作用域失败清理；内部失败标记退出公开面。
completion_evidence: packages/fly_ruler/tests/core/test_declaration_definitions.py：17项通过；tests/core/typing/declarations.py与core strict mypy50文件通过；Rust clippy通过、215项Rust回归通过。
parent: IM-46
---

## 目标

实现ParamSpec声明、显式根build/嵌套调用、可选config关联、作用域名校验和整根失败清理；保留用户api修改。

## 验收

精准类型、默认/关键字参数、自省签名、非法及重名拒绝、BaseException清理、被捕获子失败使整根失效。

## 当前下一步

已完成；后续声明扩展继续保持位置限定实例名、显式配置关联与整次构建失效契约。

## 进展

## 历史进展
