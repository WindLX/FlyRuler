---
id: IM-95
kind: work
group: workspace
title: 精简远程CI并修复测试警告
status: done
completion_note: 远程改为按范围执行 Ruff、Rust 格式、toolkit 静态/快速回归及文档构建，取消全量环境与数值测试；启用 npm/Deno/uv/just 缓存，发布核验精确 SHA 的普通 CI 并收敛安装组合。精确过滤测试剪枝提示、显式修复 SAC dtype 写入。
completion_evidence: actionlint 1.7.12 两份工作流通过；check-ci/test-ci 8 项通过（含真实 Git 中文路径）；Python Ruff 全范围367文件通过；剪枝契约16项、RL check/test28项、SAC x64/jit相关3项通过且无 FutureWarning；站点格式及独立构建通过；轻量远程 CI 37138558765 成功。
---

## 目标

按用户要求把完整测试与数值验收保留在本地，远程改为按改动触发的轻量静态检查与快速回归；发布复用同提交普通 CI，保留最终 wheel/工具产物验收；处理测试警告。

## 验收

CI 不安装全套仿真/JAX 环境、不运行四组全量测试；改动范围判断与发布门禁有回归，工作流静态验证通过；剪枝提示精确过滤而 warning 契约仍通过；SAC x64→float32 写入无 FutureWarning 且数值与 jit 回归通过。

## 当前下一步

轻量CI优化完成，实际运行约2分钟；本轮发布已由IM-94手动完成，不再启动Actions。

## 进展

用户已取消全量远程运行 37135408145，明确多数测试在本地完成、远程简单 CI/CD。记录中的 507 条警告主要为正常剪枝报告，另有 SAC 回放缓存 scatter 隐式窄化 FutureWarning。
首次轻量 CI 37138127685 已通过 Python/Rust/toolkit 静态及快速回归，约两分钟后在站点构建发现原截图准备依赖 just 私有前置步骤。将截图复制提取为 Node prepare_assets.mjs，由 pnpm docs:build 和 just _assets 共用；本地格式检查、Deno fmt/lint、站点重建通过（6.65秒），更新构建与 CI 文档。
轻量 CI 37138558765 已成功；实际 Git diff 的中文记录名默认被转义导致范围误判，改用 -z 原始路径，新增真实临时 Git 仓的中文文件名回归。check-ci/test-ci 8 项通过，重放 e6a5435→afaace1 输出仅 docs=true。
额度耗尽后仅本地修正Windows显式pnpm版本和CMake工具链选择，actionlint通过；后续提交带skip ci，不耗用本月Actions。

## 历史进展
