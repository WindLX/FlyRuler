---
id: IM-181
kind: work
group: core
title: 实现可持久化用户自定义算子call机制
status: done
completion_note: 通用用户算子机制、独立user/dev/API章节、教学示例及回归已完成，旧custom_call已删除。按用户授权将本条记录与功能一起提交；GTM数值特例及完整闭环由下游执行。
completion_evidence: packages/fly_ruler/python/fly_ruler_core/ops.py; packages/fly_ruler/rust/src/ir/call.rs; packages/fly_ruler/tests/core/test_operator_call.py; packages/fly_ruler/examples/core/operators.py; docs/guide/components/core/08-operators.md; docs/dev/components/core/14-operators.md; docs/api/core/ops.md; build/operator-call/contract-tests-final.log; build/operator-call/contract-check-core.log; build/operator-call/chapters-check-docs-commit.log; build/operator-call/chapters-test-docs-commit.log; build/operator-call/chapters-test-examples.log
---

## 目标

实现并交付可持久化的用户自定义算子机制；增加独立user/dev/api章节和教学示例，提交本功能全部修改。FlyRuler负责定义、显式注册、call声明、类型检查、后端绑定、缓存和加载，用户负责求值和导数数学。GTM三舵数值实例由下游负责。

## 验收

简单解析算子完成四后端编译/运行/保存/新进程加载；用户JAX导数经jit、linearize、四方向vmap、样本vmap、scan及系统Jacobian生效；CasADi符号实现贯通native/C++/PX4；错误定位具体定义/节点/后端/能力；实现修订改变program/native身份，无关提供者不影响缓存；既有模型入口保持，按最新授权删除旧custom_call。正式文档、示例与相关数值/工作区门禁完整。

## 方案草案

已采用稳定数学定义/版本、静态TensorSpec与属性schema、显式四后端注册、实现修订及能力、Rust结构化call、用户原生JAX/Torch导数、CasADi符号展开和既有C生成链路。注册冲突报错，绑定保持快照；加载核对提供者和plan实际需求，不自动导入。旧custom_call按授权删除。正式教程为docs/guide/components/core/08-operators.md，实现机制为docs/dev/components/core/14-operators.md，API由ops.py源码生成docs/api/core/ops.md。

## 执行切片（草案，待用户确认）

用户授权一次完成后，本人已串行落实S1通用IR/NumPy/缓存加载、S2用户导数和四方向复用、S3 CasADi/native及工程出口、S4教学示例/文档/回归。未使用subagent；未实现GTM三舵求解器，也未新增Git提交。

## 当前下一步

本条记录随本功能提交。等待用户审阅通用API与机制；审阅后由GTM会话提供三舵数值内核并进行完整Backup验收。Graph浏览器全套验收需准备Playwright Chromium 1248后重跑test-toolkit；PX4 SITL由相应工程环境的入口执行。

## 进展

2026-10-14：用户明确要通用算子定义权限，导数机制由用户后端实现提供。已核对SystemIr、ExprNode、Rust内建操作/元数据/系统Jacobian、Python lowering、JAX cubic自定义JVP、缓存身份以及Python/CasADi/native加载入口。现有custom_call拒绝任意Python对象，推荐保留并新增受注册契约约束的call。
已实现结构化Rust call、显式注册、四后端绑定、产物要求与缓存修订传播。相关测试15项通过；CSE调用次数断言正在改用运行证据。用户确认删除旧custom_call，正同步源码、示例、文档。
35项通用算子回归通过（31.82秒），包含四后端/原生值、矩阵多输入、bool输出、JVP/VJP、系统Jacobian、四方向线性化、jit/vmap/scan、新进程加载、缓存修订与快照、C++/PX4导出及native batch。变换后的JAX图中四方向SPD算例仅一次Cholesky，推送图无分解。Rust221项单测通过。静态检查和工作区门禁正在执行。
最终40项算子回归通过（41.60秒），补齐标量、所有静态属性类型及导数阶数检查。1276项core/std/release、221项Rust、51项教学测试与28项RL通过；四模型回归通过。四项根静态检查通过。文档19项工具单测、图示及21份片段示例通过，API漂移通过。Graph服务端50项、Plot49项及Python对拍、安装器31项通过；Graph浏览器8项因缺Playwright Chromium 1248未能启动，test-toolkit整体未通过。PX4 SITL未运行。
用户要求独立user/dev/api章节和新的example，并明确授权提交本功能修改。将现有05-codegen和06-extending中的专节收敛为导航，详细说明集中到用户08-operators、开发14-operators和生成的api/core/ops。
独立user/dev/API章节与教学例完成，文档构建、链接、API漂移、19项工具单测、图示和21份片段执行通过，51项例子测试通过。实际页面检查后将源码表按Python/Rust根目录分组，避免长路径挤掉职责列。核对TensorSpec输入契约新增6项测试，发现Bool扁平ABI输入未恢复布尔dtype、整数字面量未转换后端浮点Tensor，正在修复四后端adapter相关路径。
输入契约遗漏已修复：Bool恢复布尔dtype，整数字面量按后端转浮点Tensor；Torch沿用既有数组构造器保持目标设备/精度。46项算子回归全部通过（28.56秒），helper复用后的6项输入回归也通过。最终文档构建/链接/API漂移、19项工具单测、包括新章节在内的图示和21份片段示例通过；最终页面源码表可读。准备将机制、独立三层文档、教学源、测试与记录整体提交main。

## 历史进展
