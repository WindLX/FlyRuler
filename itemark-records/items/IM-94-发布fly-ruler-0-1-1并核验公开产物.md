---
id: IM-94
kind: work
group: workspace
title: 发布fly-ruler 0.1.1并核验公开产物
status: done
completion_note: 按用户额度限制停止 Actions，保留发行标签并手动补齐 Windows 产物，上传 fly-ruler 0.1.1 到 PyPI 和 GitHub Release；公开安装与工具验收通过，相关改动与记录全部提交。
completion_evidence: PyPI https://pypi.org/project/fly-ruler/0.1.1/ 包含5 wheel+sdist；GitHub https://github.com/WindLX/FlyRuler/releases/tag/v0.1.1 包含18资产（5 wheel、sdist、10工具包、2安装器），全部SHA256与本地验收文件一致。公开索引新环境安装0.1.1后 NumPy/CasADi/JAX十步轨迹、Recorder→Loader、native/C++、批处理与迁移恢复验收通过；发布版Plot读取GTM250/250/230列。Linux/mac使用37139987309已通过验收的产物（mac Intel JAX按既有策略跳过）；Windows由标签源码交叉构建，在Wine11验证NumPy/CasADi、记录回读、Graph/Plot启动、Plot查询与script init，Windows原生C++验收未运行。轻量CI37138839901耗时1分56秒；发布工作流因Windows构建环境失败，未声称整条Actions成功。
---

## 目标

提交当前已验收的 Plot、脚本 API 文档与工具依赖改动，发布 fly-ruler 0.1.1 到 PyPI 和 GitHub Release，并核验公开安装与独立工具产物。

## 验收

本地完整根级门禁与相关新增回归通过；轻量CI通过；按用户最新要求手动发布已验收的五平台产物，PyPI/GitHub文件齐全；公开索引安装核验通过；Windows原生C++未验证范围明确记录；主仓与子模块工作树干净。

## 当前下一步

0.1.1 已公开发布；后续原生 Windows C++ 验收待具备 Windows 编译环境时补测。

## 进展

用户明确授权提交、清理工作区和正式发布。版本 14 处来源均为 0.1.1，set-version 无需修改；本地及远程无 v0.1.1 标签，PyPI 0.1.1 查询返回 404；子模块工作树干净。
已提交 Graph pnpm 升级 d440b04、Plot 工作台 6ebb10e、脚本教程/API 2b0f1cd。首次根 pre-commit 静态检查通过，Python 回归 924 passed/4 skipped，唯一失败为发行测试硬编码旧版本 0.1.0；修复为 Python/Rust 版本一致性断言（c4c8aba），发布测试 10 项通过，完整门禁重跑中。
最终根 just pre-commit 退出 0，包含四组 check/test；Python 925 passed/4 skipped、Rust 216 passed，模型/工具/docs 全部通过。check-versions 通过，最终 Plot build/test-binary 通过。主仓及子模块工作树干净，准备推送 main 后等待普通 CI。
普通 CI 37134647793 因 Deno 锁文件 npm 镜像来源与 CI 官方 registry 不一致失败。规范 Graph/Plot 开发锁文件的 609 个 tarball URL，版本/integrity 不变；NPM_CONFIG_REGISTRY=https://registry.npmjs.org 下根 check-toolkit/check-docs 通过。运行时锁文件已是官方来源，无需修改。
用户取消远程全量运行，明确要求大部分验收留在本地。IM-95 已完成轻量 CI/CD：完整本地门禁已通过，远程不再重复全量回归；发布复用同一提交成功 CI，五平台仍构建并验收最终产物（3.12+uv 单组）。新增警告修复已通过局部回归。
标签 v0.1.1 已推送，发布运行 37139062437 的 workspace/version/sdist 成功；wheel 验收器另有旧版本 0.1.0 硬编码，拒绝正确的 0.1.1。为节省额度停止该运行，PyPI 仍404，无产物上传。已改为读取版本源，发布回归11项和本地真实0.1.1 wheel内容检查通过；恢复入口仍从既有标签构建产品，仅从修复提交读取验收工具，不移动标签。
用户表示当月Actions额度耗尽，要求手动完成。没有启动新的Actions；下载成功的Linux/mac产物，使用cargo-xwin和Deno从不可变标签源码补齐Windows（只增加构建用PyO3导入库特性，不改产品源码），Wine11运行检查通过；使用本机已有PyPI配置手动上传6个Python发行文件与18个GitHub资产。公开安装完整验收通过；原标签未移动，最后记录提交跳过CI。

## 历史进展
