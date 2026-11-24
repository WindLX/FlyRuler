---
id: IM-359
kind: work
group: core
title: 消除 native 资源工程 miniz 写入宏重复定义警告
status: done
completion_note: 保留禁用 deflate 的编译定义，由 miniz 派生只读 ZIP 设置。
completion_evidence: packages/fly_ruler/tests/core/test_native_resources.py::test_cpp_adapter_loads_in_new_process_after_move[external_npz] 在 CFLAGS=-Werror CXXFLAGS=-Werror 下通过。
---

## 目标

消除 external_npz 生成工程的 miniz 宏重定义诊断。

## 验收

生成工程在 C/C++ 警告视为错误时仍可构建，搬迁后能读取外置资源。

## 当前下一步

已完成。
