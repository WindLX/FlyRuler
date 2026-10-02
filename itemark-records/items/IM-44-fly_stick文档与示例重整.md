---
id: IM-44
kind: work
group: stick
title: fly_stick文档与示例重整
status: done
completion_note: fly_stick 渐进式文档、单源include页、九个示例和六个日常命令已完成；运行缺陷及其同步归 IM-45。
completion_evidence: 已核对 packages/fly_stick/docs 的7章guide和5篇dev、examples/README.md及9脚本、根站转发页与justfile；原进展保留0.1.1的构建/发布完成证据。本轮未执行发布动作，也未将IM-45的新行为验收替代原交付。
parent: IM-9
---

## 目标

让 `packages/fly_stick` 拥有自己的文档事实源与可读的示例：README 面向 PyPI，`docs/` 下按渐进式章节写用户手册与开发者手册，根站用 include 壳页转发，示例脚本从简到繁、无硬件也能安全运行。

## 范围

- `packages/fly_stick/docs/` 下的 `guide/01-install.md`…`07-troubleshooting.md`、`dev/01-architecture.md`…`04-extending.md`、`dev/api.md` 作为唯一事实源。
- 根站 `docs/guide/components/fly_stick.md`、`docs/dev/components/fly_stick.md` 改为概览加目录页；`docs/guide/components/fly_stick/*.md` 与 `docs/dev/components/fly_stick/*.md` 为只含 `<!--@include: ...-->` 的壳页；侧边栏把章节登记为子项。
- `docs/scripts/check_links.ts` 与 `check_prose.ts` 增加两个额外扫描根，使子模块章节参与链接与正文门禁，并断言壳页存在。
- `packages/fly_stick/examples/` 的模块 docstring、关键行注释与 `argparse` 参数化，新增覆盖设备描述构造、池生命周期与异常分支的示例，新增 `examples/README.md` 阅读顺序。
- `packages/fly_stick/justfile` 收敛为 6 个可见命令加 2 个私有单项入口；`README.md` 与 `AGENTS.md` 同步事实源与 include 约定。

## 验收

- `cd docs && just api && just test` 全绿，壳页与章节都参与链接、锚点与正文检查，`just _drift` 无差异。
- 预览下 `/guide/components/fly_stick/01-install`…`/07-troubleshooting`、`/dev/components/fly_stick/01-architecture`…`/dev/components/fly_stick/api` 均可打开且内容来自子模块。
- `cd packages/fly_stick && just check && just test` 通过；`just --list` 只列 6 个可见命令。
- 示例在无手柄的机器上打印中文原因并以 0 退出。

## 进展

- 章节写作进行中；壳页、侧边栏登记与示例重整已开始。
- 删除公开 API 的主动侧杆属破坏性变更，发版时 `fly-stick` 升 minor 版本；本次按发布指令统一升到 0.1.1（补丁位）。
章节、壳页与门禁已落地：`packages/fly_stick/docs/` 下 7 章用户手册 + 5 篇开发者文档 + `README.md` 全部写完，根站 12 个 include 壳页与侧边栏子项就位；`justfile` 收敛为 6 可见 + 2 私有；`README.md`/`AGENTS.md` 同步事实源约定；`examples/` 6 个改写 + 3 个新增 + `examples/README.md`。
`cd docs && just test` 全绿：链接 149 页（其中 12 页来自子模块事实源）、正文 56 页、API 缺口 0、docstring 问题 0、图示 14 页、示例 2/2、漂移比对无差异。
面向读者的正文不再出现站点口径：删除 `packages/fly_stick/docs/README.md`，转发与写作约束收进 `packages/fly_stick/AGENTS.md` 的「文档」一节，`docs/dev/api.md` 改写为「接口参考」（八个公开对象、组合方式与使用边界），各章改为指向本目录文档与 `_core.pyi`。
版本与发布：`fly-stick` 在 `Cargo.toml`、`pyproject.toml`、`Cargo.lock`、`uv.lock` 升至 0.1.1，`just check && just test` 通过后提交 `d5cbd9c`、`994b3f8`、`e0c9a2f` 并推送 `main`，附注标签 `v0.1.1` 触发 Release 工作流：sdist、x86_64 与 aarch64 wheel 构建成功，PyPI 上传成功，GitHub Release 已建。

## 当前下一步

文档结构事项已结账；IM-45修复行为后同步相关章节、存根和示例，不重新实施渐进式布局。
