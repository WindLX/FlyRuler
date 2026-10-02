---
id: IM-50
kind: work
group: proto
title: 收敛proto的justfile与发布链
status: done
completion_note: '可见命令收敛到 10 个，版本收敛到 Cargo.toml 单一事实源，新增三面 CI；首次推送暴露并修掉一处真实缺陷（maturin 只在开发者本机 PATH，未入项目依赖），修好后 CI 全绿。'
completion_evidence: 'uv run maturin build 产出 fly_ruler_proto_python-0.4.0-cp39-abi3-manylinux_2_34_x86_64.whl；GitHub Actions run 36990051599 三个 job 全绿（控制台前端、Python 绑定、Rust 内核与传输层），收尾提交 d04098a 的 run 36990845970 同样三个 job 全绿。'
parent: IM-1
---

## 目标

把 `packages/fly_ruler_proto` 的 37 个可见 just 命令收敛到少量语义清晰的入口，把每语言的单项操作收成私有入口；让包版本只有一个事实源；补一条覆盖 Rust/Python/Web 的 CI；并修掉删除 `RELEASING.md` 之后一定会失败的发布链。

## 范围

- `packages/fly_ruler_proto/justfile`：10 个可见入口（`setup`、`fmt`、`check`、`test`、`build`、`dev`、`msfs`、`check-release`、`set-version`、`pre-commit`）加私有单项入口；新增 `_check-version` 校验三处版本一致；删除成对重复的 `check-format*`；保留一个 `GDRUST_GODOT_BIN` 导出，因为 godot-rust 构建 `bindings/godot` 时需要它。
- `bindings/python/pyproject.toml`：版本改为 `dynamic = ["version"]`（由 maturin 从 `Cargo.toml` 读取），补真实 description，删死配置 `[tool.pyright]` 改 mypy strict。
- `scripts/update_version.py`：去掉 pyproject 版本编辑，模块 docstring 改为中文 Google 风格。
- `bindings/python/tests/test_core.py`：版本断言改为与安装发行版比对。
- 新增 `.github/workflows/ci.yml`（rust / python / web 三 job，不含 MSFS 与 Godot）。
- 重建 `RELEASING.md`，修复 `.github/workflows/release.yml:71` 与 `:283` 对它的依赖。
- `packages/fly_ruler_proto/AGENTS.md` 同步命令模型与文档约定。

## 验收

- `cd packages/fly_ruler_proto && just check && just test` 通过，`just --list` 只列 10 个可见命令。
- `just _check-version` 在三处版本一致时通过、不一致时非 0 退出。
- `cd bindings/python && uv run maturin build` 产出的 wheel 文件名带 `0.4.0`，且 `pyproject.toml` 内没有字面版本号。
- 推送 `main` 后新的 `ci.yml` 首次运行全绿（不打 tag）。
- `RELEASING.md` 存在且发布链引用的路径全部可解析。

## 进展

- 命令模型、版本口径与 CI 结构已定；开始落地。
- 10 个可见命令与私有分派已落地（`just --list` 只列这 10 个），`just _check-version` 输出 `版本一致：0.4.0`。
- `just check` 与 `just test` 实测全绿：clippy 含 Python 与 Web 两面，Rust 单测 107 项、`pytest` 14 项、前端 22 项通过；CI 的 rust job 用 `--exclude fly_ruler_proto_godot` 跳过需要 Godot 编辑器的成员。
- `bindings/python/pyproject.toml` 改为动态版本并接入 mypy strict，`RELEASING.md` 与 `scripts/update_version.py` 同步；wheel 产物与首次 CI 运行待推送后核对。
- 首次推送的 CI run `36989548211` 里 Python 绑定 job 失败：`uv run maturin develop` 报 `error: Failed to spawn: maturin`，原因是 maturin 只装在开发者本机 `/home/windlx/.local/bin`，不在项目依赖里。把 `maturin>=1.7` 加入 dev 依赖组并更新 `uv.lock`（提交 `6b45f91 fix(fly_ruler_proto): 把 maturin 纳入 Python 开发依赖`），本地按 CI 的 Python 步骤复跑：`maturin develop` 安装 0.4.0、`pytest` 14 passed、`ruff check` 与 `ruff format --check` 通过、`mypy` 4 个源文件无问题。
- 推送后 CI run `36990051599` 三个 job 全绿；`uv run maturin build` 产出 wheel `fly_ruler_proto_python-0.4.0-cp39-abi3-manylinux_2_34_x86_64.whl`，`pyproject.toml` 无字面版本号。
- 收尾提交 `d04098a`（`AGENTS.md` 的元描述禁令改写为只禁止描述主站文档站结构与写作规则，并去掉对主仓私有 recipe `_drift` 的引用）后，CI run `36990845970` 三个 job 全绿。
