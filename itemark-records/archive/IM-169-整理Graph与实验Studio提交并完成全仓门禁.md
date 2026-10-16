---
id: IM-169
kind: work
group: workspace
title: 整理Graph与实验Studio提交并完成全仓门禁
status: done
completion_note: 已补齐 Graph 功能文档、API 示例覆盖与 Itemark，根 pre-commit 和 Studio 独立 pre-commit 均完整通过；已提交非 ROS2 修改和实验 Studio，撤回 Studio 的共享入口迁移。
completion_evidence: '根 just pre-commit 退出码 0；packages/fly_ruler/studio/justfile pre-commit 全部通过；docs/guide/components/graph.md；docs/dev/components/graph.md；git 提交 feat(workspace): 完善Graph描述与布局并保存实验Studio，共 216 文件，ROS2 暂存项保留。'
---

## 目标

更新 Graph 描述、Markdown/KaTeX、折叠与自然布局文档和 Itemark，完成全仓 pre-commit，提交非 ROS2 改动并纳入实验性 Studio 代码；撤回 Studio 的根 README、CI 和正式文档迁移。

## 验收

Graph 功能与文档一致；实验性 Studio 保留源码和独立验证但不接管稳定入口；全仓门禁通过；提交排除 ROS2 gitlink、.gitmodules、ROS2 导航/文档/工作事项与相关 pyproject 修改。

## 当前下一步

本轮已完成；Studio 后续完善仍通过独立源码入口推进。

## 进展

2026-10-12：按用户最新要求备份并撤回 Studio 的共享入口迁移，保留 Graph 文档新增部分；Studio 自身 pre-commit 完整通过。根级门禁的静态与文档检查通过，Python 全量测试正在执行，已发现一项失败待定位。
- 2026-10-12：全仓 Python 回归 1199 项通过、4 项跳过；唯一失败为新 description 属性未登记示例目录，已补齐目录及可执行 DSL 示例，正在窄回归后重跑完整门禁。

- 2026-10-12：重新运行根 pre-commit：静态与文档检查、218 项 Rust、1200 项 core/std/发行回归、50 项教学示例、28 项 RL 和 53 项 Quad 测试通过；GTM 模型回归执行中。
- 2026-10-12：根 just pre-commit 完整通过：所有静态检查、Rust/core/std/示例/RL、四模型、Graph/Plot、31 项安装器、文档 19 项单测、图示、20 个教学脚本与 8 项 CI 测试均通过；Graph 浏览器 8 项通过。Studio 独立 pre-commit 此前完整通过。

## 历史进展
