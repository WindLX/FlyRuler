---
id: IM-49
kind: work
group: proto
title: 建立proto独立手册与示例阶梯
status: done
completion_note: proto 主仓壳页与侧边栏、子仓 guide 八章 + dev 六章 + 五个高级专题、示例阶梯与截图资产、安装脚本一路做完并发布 v0.4.0；曾经的两个文档门禁阻塞（_api 54 缺口、_snippets 报 SystemDefinition 缺 instance_name）已随 IM-51 的 core 重构收尾消失。
completion_evidence: cd docs && just check 全绿（Checked 167 formal pages，31 页来自子模块；prose 94 页；API docstring 缺口 0）；子仓 run 37009517413 三个 job 全绿；tag v0.4.0 与 Release 已发布。
parent: IM-1
---

## 目标

让 `packages/fly_ruler_proto` 像 `packages/fly_stick` 一样自足：用户手册、开发者手册与接口参考的正本住在子仓自己的 `docs/` 下，主站只用 `<!--@include-->` 壳页转发；README 面向 PyPI/GitHub 读者；示例脚本变成由简到繁的渐进阶梯；Python 侧注释统一中文 Google 风格。

## 范围

- `packages/fly_ruler_proto/docs/guide/01-install.md`…`07-troubleshooting.md` 七章用户手册。
- `packages/fly_ruler_proto/docs/dev/01-architecture.md`…`09-extending.md` 九章开发者手册，另加 `docs/dev/api.md` 接口参考（Python 公开面与 Rust 公开模块两节）；Godot 只在 `01-architecture.md` 标为实验性。
- `packages/fly_ruler_proto/README.md`、`bindings/python/README.md`、`core/README.md`、`server/README.md`、`web/README.md`、`bindings/{godot,msfs}/README.md` 的读者向改写与交叉链接。
- `bindings/python/examples/` 重排为 8 个阶梯示例与 `examples/README.md`；`bindings/python/tests/test_core.py` 的注释。
- 主仓 `docs/guide/components/proto.md`、`docs/dev/components/proto.md` 改为概览加目录页，`docs/{guide,dev}/components/proto/*.md` 为壳页。
- `docs/scripts/check_links.ts`、`check_prose.ts` 增加 proto 两个额外扫描根；`docs/package.json` 的 prettier 覆盖新增目录；`docs/.vitepress/config.mts` 登记章节。

## 验收

- `cd docs && just api && just test` 全绿，proto 章节参与链接、锚点与正文门禁，壳页存在性断言通过。
- 预览下 `/guide/components/proto/01-install`…`/07-troubleshooting`、`/dev/components/proto/01-architecture`…`/dev/components/proto/api` 全部 200 且正文来自子模块。
- `bindings/python/examples/` 八个示例在无服务端时打印中文原因并以非 0 退出；MSFS 两个示例在缺少前提时说明原因并以 0 退出。
- 子仓 `docs/` 与 `README.md` 内不出现站点结构、维护流程、门禁命令或写作规则的元描述。

## 进展

- 已确认章节清单、示例阶梯与读写口径；开始写作。
- 子仓用户手册七章、开发者手册十章与接口参考 `docs/dev/api.md` 已落盘；`bindings/python/examples/` 重排为 8 个阶梯示例并新增 `examples/README.md`，无服务端时 02–06 以非 0 退出、MSFS 两例以 0 退出。
- 主仓 17 个壳页与两个概览页已就位，`docs/.vitepress/config.mts` 侧边栏、`docs/package.json` 的 prettier glob、`check_links.ts`/`check_prose.ts` 的额外扫描根、`.github/workflows/docs.yml` 的子模块拉取均已更新；正文门禁实测 `Checked 87 formal pages: prose rules.`。
- 子仓提交 `a7e829e`（手册与发布说明）、`ba3863e`（命令入口收敛）、`fb39ff6`（CI）、`3e29359`（示例阶梯）、`6b45f91`（maturin 开发依赖）已推到 `origin main`；子仓内 `just check` 与 `just test` 全绿。
- 站点门禁实测：`pnpm docs:build`、prettier、`deno fmt`/`lint`/`check`、`ruff`、`mypy`（17 个源文件）、链接（`Checked 163 formal pages，其中 29 页来自子模块文档事实源`）、正文（90 页）、图示（14 页）、`api-drift`、`check-docstrings`（问题 0 处）全部通过；17 条 proto 路由在预览下全部 200 且正文来自子模块。
- 全站 `just test` 的 `_api` 与 `_snippets` 两步暂未通过，读数分别是 `API docstring 门禁失败：缺口 54 个对象`（全为 `fly_ruler_core|`）与 `docs/examples/std_workflow.py` 的 `TypeError: SystemDefinition.__call__() missing 1 required positional argument: 'instance_name'`；两者都由正在并行进行的 core 重构引入（`git status --porcelain packages/fly_ruler` 106 项，含删除 `fly_ruler_core/artifact_store.py`），属 IM-51 范畴，待其落地后复跑。
