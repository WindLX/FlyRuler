---
id: IM-94
kind: work
group: workspace
title: 发布fly-ruler 0.1.1并核验公开产物
status: in_progress
completion_note: ''
completion_evidence: ''
---

## 目标

提交当前已验收的 Plot、脚本 API 文档与工具依赖改动，发布 fly-ruler 0.1.1 到 PyPI 和 GitHub Release，并核验公开安装与独立工具产物。

## 验收

完整根级 pre-commit、版本校验和普通分支 CI 通过；v0.1.1 发布工作流成功，PyPI 与 GitHub Release 产物齐全；公开安装最小任务通过；主仓与子模块工作树干净。

## 当前下一步

提交验收修复，等待轻量 CI 后恢复尚未上传的 v0.1.1；核验五平台产物与公开安装。

## 进展

用户明确授权提交、清理工作区和正式发布。版本 14 处来源均为 0.1.1，set-version 无需修改；本地及远程无 v0.1.1 标签，PyPI 0.1.1 查询返回 404；子模块工作树干净。
已提交 Graph pnpm 升级 d440b04、Plot 工作台 6ebb10e、脚本教程/API 2b0f1cd。首次根 pre-commit 静态检查通过，Python 回归 924 passed/4 skipped，唯一失败为发行测试硬编码旧版本 0.1.0；修复为 Python/Rust 版本一致性断言（c4c8aba），发布测试 10 项通过，完整门禁重跑中。
最终根 just pre-commit 退出 0，包含四组 check/test；Python 925 passed/4 skipped、Rust 216 passed，模型/工具/docs 全部通过。check-versions 通过，最终 Plot build/test-binary 通过。主仓及子模块工作树干净，准备推送 main 后等待普通 CI。
普通 CI 37134647793 因 Deno 锁文件 npm 镜像来源与 CI 官方 registry 不一致失败。规范 Graph/Plot 开发锁文件的 609 个 tarball URL，版本/integrity 不变；NPM_CONFIG_REGISTRY=https://registry.npmjs.org 下根 check-toolkit/check-docs 通过。运行时锁文件已是官方来源，无需修改。
用户取消远程全量运行，明确要求大部分验收留在本地。IM-95 已完成轻量 CI/CD：完整本地门禁已通过，远程不再重复全量回归；发布复用同一提交成功 CI，五平台仍构建并验收最终产物（3.12+uv 单组）。新增警告修复已通过局部回归。
标签 v0.1.1 已推送，发布运行 37139062437 的 workspace/version/sdist 成功；wheel 验收器另有旧版本 0.1.0 硬编码，拒绝正确的 0.1.1。为节省额度停止该运行，PyPI 仍404，无产物上传。已改为读取版本源，发布回归11项和本地真实0.1.1 wheel内容检查通过；恢复入口仍从既有标签构建产品，仅从修复提交读取验收工具，不移动标签。

## 历史进展
