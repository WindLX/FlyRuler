---
id: IM-34
kind: work
group: docs
title: 让 api-drift 门禁不依赖 git 未跟踪状态
status: todo
completion_note: ''
completion_evidence: ''
parent: IM-9
---

## 目标

让 `docs/justfile` 的 `api-drift` 门禁在 `docs/api/` 尚未纳入版本控制时不再静默通过。现在的实现是「记录 `git status --porcelain -- api` 前后快照并比较」，而 `docs/api/` 当前 `git ls-files` 计数为 0、`git status` 恒为 `?? docs/api/`，因此 before 与 after 永远相同，门禁即使源码变更导致生成结果变化也不会失败。

## 验收

- `just api-drift` 不依赖 `git status` 的脏/净状态：改为把 API 参考重新生成到临时目录后与工作树逐字节比较（或在 `docs/api/` 已纳入版本控制时用 `git diff --exit-code`）。
- 制造一处可观察的源码变更（例如改一个导出函数的签名）后，`just api-drift` 必须失败；恢复后必须通过。两条证据都要记录。
- `docs/AGENTS.md` 与 `docs/dev/components/docs.md` 里关于该门禁的描述与新实现一致。
- 若选择「把 `docs/api/` 提交进版本控制」这一路线，需要用户执行提交动作，本条目只记录前提与验证方法。

## 当前下一步

与用户确认路线：把生成结果纳入版本控制（门禁立刻生效，代价是每次改注释都要重新提交生成页），还是把门禁改成「生成到临时目录 + 逐字节 diff」（不依赖 git，但每次运行多花一次生成时间）。确认后实现并留下失败/通过的实测证据。

## 来源明细

- 2026-10-01 复跑全量门禁时发现：`git ls-files docs/api | wc -l` = 0，`git status --porcelain -- docs/api` = `?? docs/api/`（整个 docs 重构尚在工作树中未提交：`guide/`、`dev/`、`api/` 均为未跟踪，HEAD 仍是旧的 `docs/components`、`docs/reference`、`docs/start` 布局）。
- `docs/justfile` 的 `api-drift` 用 `before="$(git status --porcelain -- api)"` 与 `after="$(...)"` 比较，因此在未跟踪状态下 before == after，`just api-drift` exit 0 属假通过。
- 本轮实测：`just api` 生成 133 页（删除 `docs/api/evtol/model.md` 后由 134 减为 133），两条 docstring 门禁 0 新增 0 已知。
