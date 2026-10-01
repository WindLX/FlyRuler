---
id: IM-35
kind: work
group: core
title: 加固 wheel scripts 目录的自解包缓存清理
status: done
completion_note: 构建前重建整个 wheel-data，工具编译不在脚本目录运行；任意残留缓存都被清除，正常 uv 自动同步恢复。
completion_evidence: 2026-10-02：注入 build/wheel-data/scripts/unexpected-release-cache 后 just build-wheel 通过且残留移除；发行脚本目录仅 fr-graph/fr-plot；根仓与 models/fr_quad 下不使用 UV_NO_SYNC 的 uv run import 均通过。round-local-wheel-build.log 与 round-local-wheel-build-final.log。
parent: IM-36
---

## 目标

消除「wheel scripts 目录里出现 Deno 自解包缓存目录」导致的 `uv run` 全线失败，并让失败信息直接指向修法。现状：`scripts/build_tools.py` 会清理 `.fr-graph`、`.fr-plot` 两个已知缓存目录，`scripts/build_wheel.py` 会断言 wheel scripts 目录里恰好只有两个原生可执行文件；但只要一次 `deno task compile` 被中断、或直接跑 `deno compile` 而未走 `build_tools.py`，缓存目录就会留在 `packages/fly_ruler/build/wheel-data/scripts/` 下。此后仓库里任何 `uv run` 的自动 sync 都会失败并卸载 `fly_ruler`：

```
error: Failed to install: ... Wheel contains an invalid entry (directory) in the scripts directory
```

这条信息完全不提缓存目录，排查成本高（本轮两个子代理各踩一次，只能全程加 `UV_NO_SYNC=1` 绕过）。

## 验收

- wheel 打包前对 `build/wheel-data/scripts/` 做一次通用清理或校验：除两个可执行文件之外的任何条目都移除（或报出条目名），不再只针对 `.fr-graph`、`.fr-plot` 两个硬编码名字。
- `uv run` 在出现该状态时给出可执行的提示（或在 sync 前自动清掉缓存），不再以 pip 的安装错误收尾。
- `packages/fly_ruler/AGENTS.md` 里关于「工具从干净 staging 构建」的段落补上这条症状与修法。
- 证据：人为在 `build/wheel-data/scripts/` 放一个目录后跑 `just build-wheel`，必须成功或报出目录名；恢复后 `uv run python -c "import fly_ruler_core"` 在仓库根与任一模型包下都成功（不使用 `UV_NO_SYNC`）。

## 当前下一步

已完成；遇到脚本目录污染先执行 just build-tools 重建发行数据，相关边界已写入 packages/fly_ruler/AGENTS.md。

## 来源明细

- 2026-10-01：IM-32 的模型包子代理与 evtol 子代理都遇到该状态（`.`fr-graph/f55b124eabd1196c/` 残留），被迫全程 `UV_NO_SYNC=1`；`packages/fly_ruler/pyproject.toml:33` 的 `data = "build/wheel-data"` 是把该目录打进 wheel 的入口。
- 既有防护：`scripts/build_tools.py:448-465` 会把 `.fr-graph`/`.fr-plot` 移到 `build/tool-cache/<tmp>/` 后清空输出目录再重新打包；`scripts/build_wheel.py:28-36` 断言恰好两个可执行文件，否则 `RuntimeError("wheel scripts must contain exactly the two native executables")`。
- 我收尾时的实测：`just build-tools` 重建两个工具后，`build/wheel-data/scripts/` 恰好只有 `fr-graph` 与 `fr-plot`，模型包下 `uv run` 原生 sync 恢复正常（`sync ok`）。
