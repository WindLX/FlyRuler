---
id: IM-243
kind: work
group: std
title: 重构units类型契约并支持数值Sequence
status: done
completion_note: 37 个换算入口保持不变，units 与新增 core numeric 无 Any/cast/type-ignore；普通数值 Sequence 返回 float64 数组，原生数组/Signal 保持算术与微分语义。类型、回归、示例、正式文档及生成 API 已交付。本事项相关验收通过；全包门禁受缺少可选 torch 和用户 GTM 重构文档缺口影响，未宣称全绿。
completion_evidence: packages/fly_ruler/python/fly_ruler_core/numeric.py；packages/fly_ruler/python/fly_ruler_std/libs/units.py；tests/std/libs/test_units_contract.py 597 passed；libs 分组 699 passed；Signal Blocks 19 passed；test_example_catalog.py 修复后 3 passed；test-examples 64 passed/3 skipped；strict mypy numeric、units、typing/units.py、examples/std/units.py 通过；check-models 通过；core/std API 漂移、units 文档片段执行、docstring 风格门禁通过。详见进展中的全包结果。
---

## 目标

保留 units 全部调用入口，移除 Any，支持普通数值 Sequence；保留原生数组与 Signal 的运算、微分和符号语义。

## 验收

- 标量、Sequence、NumPy、Signal 的返回类型有静态检查；JAX、CasADi 原生路径有类型与运行回归。
- 九类全部换算方法有回归，包含嵌套/空/非法 Sequence、整数数组、温度偏移、输入不变及 Signal 编译。
- 更新示例、用户/开发文档和生成 API，执行相关窄检查及适用分组门禁。

## 当前下一步

本次 units 重构已完成。若需工作区全量门禁全绿，由环境维护者补齐可选 torch 后运行 check-packages/test-packages；GTM 当前重构所有者补齐其 API 注释/别名与文档，再运行 check-docs。本次不修改这些独立范围。

## 进展

2026-11-05：已核对现有实现、调用、规则和静态检查入口。已有用户修改不属于本事项；不创建分支、提交或推送。
2026-11-05：完成 core numeric 算术 Protocol/序列适配及全部 37 个 units 方法重构，保持常量与运算顺序；新增 597 项契约回归和全部方法的 assert_type 用例。libs 分组 699 passed、Signal Blocks 19 passed。已从工作区锁文件补装 CPU JAX，JAX jit/微分与 CasADi DM/SX/MX 求导均实际通过。用户/开发文档、示例与 core/std 生成 API 已更新，正在执行根 check-packages/check-models/check-docs 与 test-packages。
2026-11-05：新增 public core.numeric 触发既有示例目录覆盖检查，已将 13 个公开类型/运算成员及回归和类型证据登记到 std.engineering；test_example_catalog.py 3 passed。units 与静态用例另以 strict mypy 通过；core/std API 漂移、文档 units 教学源执行和全仓 docstring 风格门禁通过。check-models 三个共享模型全部通过。
2026-11-05：最终全包 test-packages：Rust 测试通过；Python 2315 passed、106 skipped、40 failed（39 项为未安装 torch；1 项为新增 numeric 公开面未登记，已补齐 catalog 并单独 3 passed），未重跑未改变的全量套件。独立 test-examples 为 64 passed/3 skipped（native/C++/PX4 显式环境目标）；check-packages 的 core strict mypy、lint/format 通过，std 全量 mypy 唯一失败为未安装 torch；check-docs 构建/格式/类型/链接/正文通过，API 门禁失败仅为 GTM 16 个既有注释/别名缺口。core/std API 漂移与 docstring 风格另行通过。记录的完成不代表上述跨范围全量门禁通过。
