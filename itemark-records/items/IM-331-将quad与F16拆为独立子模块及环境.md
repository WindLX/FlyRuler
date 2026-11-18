---
id: IM-331
kind: work
group: workspace
title: 将quad与F16拆为独立子模块及环境
status: done
completion_note: quad/F16 已作为独立子模块交付，目录历史保留，使用发行 SDK 及各自锁文件与环境；根 workspace、验证、文档转发与 CI 源码已同步；两个远端 main 更新且实际固定提交检出通过。
completion_evidence: .gitmodules、pyproject.toml、uv.lock、justfile、models/fr_quad/pyproject.toml、models/fr_f16/pyproject.toml；独立数值测试 80+55 通过、12 个离线示例与 dry-run 通过、4 次 wheel/sdist 隔离安装通过、根四组静态门禁及远端 gitlink 检出通过；远端 Actions 为 startup_failure，未完成远端 CI 验收。
---

## 目标

将 fr_quad 与 fr_f16 从根 uv workspace 拆为与 GTM 一致的独立 Git 子模块，使用发行 SDK、独立 uv.lock/.venv、验证与文档事实源；用户授权本地提交并直接强制覆盖两个远端 main，不备份，不推送主仓，不提交 ROS2。

## 验收

两个模型独立解析及安装、数值回归、构建与隔离安装通过；根依赖与日常门禁不再包含这两个包；文档转发、CI 子模块来源与路径同步；远端能克隆固定 gitlink。

## 当前下一步

拆分完成。远端 Actions 未创建 job，账号所有者可从进展中的两个 run 页面查看 GitHub 启动诊断；目前 API 无日志，浏览器检查通道不可用，未确定启动失败原因。主仓只本地提交，不推送；ROS2 与 Godot 并行改动留在原处。

## 进展

- 2026-11-18：已用 subtree split 保留两个模型在主仓中的目录历史，原路径登记为独立 gitlink；各自使用 PyPI SDK 0.3.3 和独立 uv.lock/.venv。根 uv 解析图与环境已移除 quad/F16，check-models/test-models 仅保留 eVTOL。18 个章节正文迁入子仓并由主站 include 转发，独立 CI 与发行安装验收已接入；ROS2 和并行发生的 Godot 改动不纳入本轮提交。quad 80 项测试、6 个离线示例，两个模型的 wheel/sdist 隔离安装及根四组静态门禁、文档 21 项单测和 22 页图示检查通过；F16 全套数值回归仍在运行。
- 2026-11-18：独立环境最终验收：quad 80 passed、F16 55 passed；各 6 个离线示例及 F16 手柄 dry-run 通过；两个包的 wheel/sdist 共 4 次隔离安装、Twine 元数据检查通过。root check-packages/check-models/check-toolkit/check-docs、eVTOL 6 项测试、CI scope 14 项回归、文档 21 项单测与 22 页图示检查通过。两个子仓 main 已按授权使用 --force 更新：quad e384948，F16 e42754d；新的最小父仓通过固定 gitlink 从远端实际初始化两个子模块，独立 uv lock --check 通过。GitHub Actions 两仓均在启动前返回 startup_failure，没有创建 job 或日志；actionlint 和四个 action 的远端 tag 检查通过，未把远端 CI 记为通过。运行页面分别为 https://github.com/WindLX/fr_quad/actions/runs/44263965319 与 https://github.com/WindLX/fr_f16/actions/runs/44264327550。

## 历史进展
