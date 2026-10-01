---
id: IM-30
kind: work
group: core
title: 修复 C++ 工程导出模板与 CasADi 3.8.1 不兼容
status: todo
completion_note: ''
completion_evidence: ''
---

## 目标

修复 C++ 工程导出的既有缺口：`packages/fly_ruler/python/fly_ruler_core/codegen/casadi/templates/cpp_project/flyruler_model.cpp.jinja2:29-31,35-37` 调用 `*_init_mem` / `*_free_mem`，而 CasADi 3.8.1 生成的 `src/combined.h` 只提供 `_checkout` / `_release` / `_incref` / `_decref` / `_alloc_mem`，导致 `pytest tests/core/codegen/test_project_export.py::test_cpp_project_builds_and_smoke_runs` 的 `cmake --build` 失败。

## 验收

该测试通过；模板按当前 CasADi 生成代码的函数名与生命周期正确初始化与释放内存；`just test-python-core` 全绿。
