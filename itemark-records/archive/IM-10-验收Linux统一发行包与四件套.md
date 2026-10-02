---
id: IM-10
kind: work
group: workspace
title: 验收Linux统一发行包与四件套
status: done
completion_note: 完整非editable manylinux_2_28 Linux x86_64 wheel 已构建；六个新pip/uv环境及glibc2.28普通用户只读安装验收通过；23模板、真实Graph/Plot、三后端/native/C++与记录回读均有效。
completion_evidence: dist/fly_ruler-0.1.0-cp39-abi3-manylinux_2_28_x86_64.whl；packages/fly_ruler/build/reports/final-wheel-evidence.json、glibc28-wheel-evidence.json、core-std-tests.log、engineering-checks.log；core/std768通过4跳过，根三组检查及models/toolkit测试通过。
parent: IM-1
---

## 目标

构建 fly-ruler Linux x86_64 完整非 editable wheel，在 glibc 2.28 和全新 CPython 3.12/3.13/3.14 环境验证四件套。

## 验收

pip/uv 隔离安装；类型、模板、原生能力、三后端轨迹、Recorder/Loader 往返、Graph 模型和 Plot 真实 Parquet；只读安装目录运行；默认不依赖 SDK 子模块。

## 当前下一步

平台实测由 [[IM-61]] 接续，正式发布由 [[IM-61]] 接续；本轮完整Linux验收已完成。

## 进展

2026-10-01：按用户确认的实施方案建立事项；尚未完成验收。
- 2026-10-01：按用户新指令完成历史过滤与快照树清理，误提交target的1562个追踪路径已彻底退出主仓可达历史，保留本机目录；git fsck通过，对象库504MiB降到42.13MiB。完整备份在仓库外 FlyRuler-history-backup-before-target-removal-20261001。
- 2026-10-01：独立工程验收程序已通过开发环境三后端十步完整轨迹、Loader逐行往返、Graph模型及资源、Plot真实Parquet点值和native生成执行；这只是开发环境证据，最终wheel隔离验收仍在进行。manylinux glibc2.28中Rust1.97.1编译已通过。
- 2026-10-01：根 check-packages/check-models/check-toolkit 已通过；完整core/std回归767通过4跳过1失败，定位为CasADi3.8.1 C++导出模板调用不再公开的alloc/init/free memory函数。正在做最窄checkout/release适配，保留注释/API，修复后重建最终wheel。
2026-10-01：修复CasADi3.8.1 C++模板memory API后重建，CPython3.12/3.13/3.14×pip/uv六新环境、glibc2.28无源码/SDK/Node/Deno/Cargo/Maturin容器均完成native与C++编译执行、真实工具数据、只读目录及三后端回归。

## 历史进展
