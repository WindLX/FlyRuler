---
id: IM-278
kind: work
group: core
title: 落实Python模块与注释规范并收回积分器公开面
status: done
completion_note: 已落实命名、辅助代码、导出与注释规范；integrator 明确为 core 内部实现，包入口空导出，类与查询迁入私有实现，生成 API 不再收录。
completion_evidence: docs/dev/python-module-conventions.md；CONTRIBUTING.md；integrator/_tableau.py 与 _catalog.py；test_integrator.py 68 passed；just _check-python-core；docs just check、just _drift 通过，core 参考由30页回到28页且无integrator页面。
---

## 目标

落实已同意的模块命名、辅助代码、导出与注释规范；按用户明确的内部用途撤回 integrator 公共 API。

## 验收

正式规范接入开发导航和 CONTRIBUTING；integrator 及子实现不进入生成 API，用户仍以 ModelSettings.integrator 选择方法；内部调用与真实数值/缓存行为通过测试；文档构建与 API 漂移通过。

## 当前下一步

本轮已完成；后续按触及的 module 逐步应用规范，不进行全仓批量改名。

## 进展

用户确认 integrator 不提供公共 API，撤回上一轮把 ButcherTableau 和目录查询公开的设计；ModelSettings.integrator 仍是用户选择入口，数值公式和保存目标行为不变。
正式规范接入开发导航和 CONTRIBUTING；既有数据对象规范不再以公开构造积分表为示例；本轮未运行全仓 pre-commit 或重建 native/C++。

## 历史进展
