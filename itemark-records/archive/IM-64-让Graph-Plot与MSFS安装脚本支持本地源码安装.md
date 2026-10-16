---
id: IM-64
kind: work
group: workspace
title: 让Graph、Plot与MSFS安装脚本支持本地源码安装
status: done
completion_note: Graph/Plot/MSFS 三个安装脚本的本地源码安装能力与文档口径已交付并验证。
completion_evidence: proto 子仓提交 2728a81（34e8017..2728a81）推送 main，CI run 37092452298 completed/success；主仓提交 cd27748（e2af4cd..cd27748）推送 main，CI run 37092464458（Check FlyRuler workspace）completed/success；本机 tests/tools 22 passed、proto unittest 6 OK、just _msfs-check、cd docs && just check、version.py check --expect 0.1.0 全绿。
---

## 目标

让 Graph、Plot 与 MSFS 三个安装脚本除了从 GitHub Release 下载之外，还能直接从本地源码树安装（`--source DIR` 指定仓库目录），并同步文档口径。用户要求：graph/plot/msfs 的安装脚本支持从本地源码安装/卸载，更新 docs 与 fly-ruler 的 README。

## 范围

- `packages/fly_ruler/graph/scripts/install.sh`、`packages/fly_ruler/plot/scripts/install.sh`：新增 `--source DIR`（候选为 `DIR` → `DIR/packages/fly_ruler/<tool>` → `DIR/<tool>`，认定标志是同时存在 `justfile` 与 `version.json`）与 `--no-build`；有 `bin/<app>` 直接用，否则在源码根执行 `just build`；源码安装的版本号取自工具目录 `version.json`。两脚本除工具名外逐字节相同（rename 后 `diff` 为空）。
- `packages/fly_ruler_proto/scripts/install-msfs.sh`：新增 `--source DIR`（要求目录含 `scripts/package_msfs_bundle.sh`，产物用 `<DIR>/dist/fly-ruler-msfs`，缺失时在源码根执行 `just msfs package`）与 `--no-build`；源码模式版本标签为 `local-<Cargo.toml 版本>`（如 `local-0.4.0`），依赖只需要 `sha256sum`，全程不联网。
- 参数面：`--source` 与 `--version` 互斥；`--no-build` 只能与 `--source` 同用；dry-run 只打印计划，不构建也不写磁盘。非法组合统一退出码 2。
- 回归测试：`packages/fly_ruler/tests/tools/test_installers.py` 增加源码模式用例（假 `just`、`$JUST_LOG`、假 curl/unzip 断言不联网），共 22 passed；新增 `packages/fly_ruler_proto/scripts/tests/test_install_msfs.py`（6 个用例，纯标准库 unittest，Linux 之外跳过），`packages/fly_ruler_proto/justfile` 的 `_msfs-check` 首行执行该 unittest，仍随后跑 Windows xwin clippy。
- 文档：`docs/guide/components/graph.md`、`docs/guide/components/plot.md`、`docs/guide/installation.md`、根 `README.md`、`packages/fly_ruler/README.md`、`packages/fly_ruler/graph/README.md`、`packages/fly_ruler/plot/README.md`；proto 侧 `docs/guide/01-install.md`、`docs/guide/07-troubleshooting.md`、`bindings/msfs/README.md`、`README.md`、`AGENTS.md`。

## 验收

- 三个脚本在仓库根、包目录、工具目录三种 `--source` 取值下都能安装成功；源码安装后 Graph/Plot 的可执行文件与 MSFS 的版本目录、`current` 软链、命令、配置全部就位。
- 未预先构建时可现场构建；`--no-build` 在产物缺失时报错并提示先构建（Graph/Plot 提示 `just build`，MSFS 提示 `just msfs package`）。
- 安装过程不访问网络：测试用假 `curl`/`unzip` 记录调用，断言日志不存在。
- MSFS 源码安装的版本目录名带 `local-` 前缀，与 Release 版本目录并存，`current` 指向最后一次安装。
- `uv run --no-sync pytest packages/fly_ruler/tests/tools -q` 22 passed；`python3 -m unittest discover -s scripts/tests -q` 在 proto 子仓 6 OK；`just _check-scripts`、`just _check-version`、`just _msfs-check` 与 `cd docs && just check` 全绿；`python3 packages/fly_ruler/scripts/version.py check --expect 0.1.0` 版本一致。

## 当前下一步

无（已交付并完成主干 CI 核对）

## 进展

- graph/plot 脚本改造完成并验证两脚本 rename 后 `IDENTICAL_AFTER_RENAME`；`sh -n` 通过。
- MSFS 脚本从 528 行改到 639 行，新增 `SOURCE_DIR/SOURCE_ROOT/SOURCE_BUNDLE/NO_BUILD` 与 `resolve_source_dir`、`bundle_complete`、`prepare_source_bundle`、`source_version_label`；`verify_bundle` 报错文案去掉 zip 假设。
- 沙箱探针 `/tmp/msfs_source_probe.sh`（假 HOME/XDG、PATH 中无 curl/unzip、假 `just`）覆盖 dry-run 不写、源码安装、缺产物 `--no-build` 报错、自动构建、构建失败中止、四类参数错误、卸载与 `--purge`，27/27 PASS。
- 文档全部更新；proto 与主仓门禁复跑全绿。
- 踩坑：`docs` 的 `format:check` 用 `prettier --check --prose-wrap never`，在 `docs/` 里不带该 flag 执行 `prettier --write` 会把既有表格重新 padding 导致门禁失败，正确写法是 `pnpm exec prettier --write --prose-wrap never <file>`。
- 同一工作树里有其他会话未提交的 JAX 精度契约改动（`docs/guide/installation.md` 的 JAX 段、`IM-63` 记录、`packages/fly_ruler/tests/core/test_jax_precision.py` 等）：本次提交只 `git add` 自己的文件，`docs/guide/installation.md` 只暂存 `--source` 那一块。
主干 CI 回填：proto run 37092452298 completed/success；主仓 Check FlyRuler workspace run 37092464458 completed/success。
