---
name: flyruler-release
description: 准备、执行或核验 FlyRuler 工作区的 fly-ruler、fly-ruler-proto-python 与 fly-stick 发布。用于发布门禁、统一版本更新、标签推送、CI/CD 排障及发布后安装核对。
---

# FlyRuler 发布

先确定目标包、版本与本次授权：仅准备，还是包括提交、推送和正式发布。用户只要求准备时，完成可审阅的本地结果；已明确授权实际发布时直接执行。调用本技能本身不扩大推送或上传权限。

## 选定实际 Git 仓库

从工作区根定位以下目录；读根及目标目录的 `AGENTS.md`，进入目标目录运行 `just --list`。以当前 justfile、版本脚本与工作流为执行事实源，版本号由用户指定或依据修复范围提出，不照抄示例版本。

| 目标 | 执行与提交目录 | 版本入口 | 发布工作流 | 发行范围 |
| --- | --- | --- | --- | --- |
| fly-ruler | 主仓；包级命令在 `packages/fly_ruler` | 包内 `just set-version X.Y.Z` | 主仓 `.github/workflows/build-wheels.yml` | PyPI `fly-ruler`：core/std、Rust 扩展、类型、codegen 模板；Graph/Plot 网页随 wheel/sdist 收录，Graph 保留 fr-graph Python CLI，Plot 仅 Python API |
| proto | `packages/fly_ruler_proto` 独立仓 | `just set-version X.Y.Z` | `.github/workflows/release.yml` | PyPI `fly-ruler-proto-python`、crates.io `fly_ruler_proto_core`、服务/Web/MSFS 包与 `install-msfs.sh` |
| stick | `packages/fly_stick` 独立仓 | `just set-version X.Y.Z` | `.github/workflows/release.yml` | PyPI `fly-stick` 的 Linux x86_64/aarch64 wheel、sdist 与 GitHub Release |

三个仓库各自打 `vX.Y.Z`，不是一起升级或给主仓打子包 tag。proto 的协议版本也由同一版本脚本同步；stick 只支持 Linux，不能把无硬件测试当作真机验收。

- fly-ruler：发布前读主仓 `RELEASING.md`；Python 包与 Graph/Plot 共同版本，两套网页进入 wheel/sdist，不提供独立工具包或安装器。
- proto：发布前读 `packages/fly_ruler_proto/RELEASING.md`；其 crates.io、PyPI 与 GitHub Release 作业可能独立成功，不能只看 Release 页面判断全部发布成功。
- stick：发布前读本仓 `CHANGELOG.md`、`justfile` 与两个 `.github/workflows/*.yml`；PyPI 与 GitHub Release 作业独立，分别核验。

## 发布顺序

1. **盘点与门禁。** 用 `git status --short`、`git diff` 与子模块状态辨认当前修改。保留用户并行修改与 ignored 数据。fly-ruler 在主仓跑 `just pre-commit`；proto/stick 在各自仓跑 `just pre-commit`。proto 具备 Windows 交叉工具链与 MSFS SDK 时再跑 `just check-release`；缺少这些环境时记明本地未测范围，查看对应 CI 构建证据。proto 的 pre-commit 会格式化文件，跑完复核 diff。
2. **更新版本。** 在目标包运行 `just version`，再 `just set-version X.Y.Z`。不手工改 pyproject、Cargo、锁文件、协议版本或前端版本。按脚本实际提示刷新锁文件；正式发布不使用 `--no-locks` 跳过必要同步。fly-ruler 在主仓再跑 `just check-versions`，目标包运行 `just check`。如果门禁后又改了实现或示例，重跑相应测试；仅版本同步不需要凭空重复整套数值回归。
3. **审核发行内容并提交。** 更新已有发行说明，确认类型声明、模板、安装脚本与必要资源不会漏包。可用目标 `just build` 看本机产物；本机 Linux wheel 的 glibc 标签不等于正式 manylinux 2.28 产物。审阅暂存清单，只提交本次范围，标题使用 `类型(范围): 中文说明`，如 `chore(core): 准备下一版本发行`。子模块先在所属仓提交；需要主仓引用新版本时，再在主仓提交其 gitlink，保留其他子模块修改。
4. **推送分支并等普通 CI。** 实际发布已获授权后，检查 `git remote -v` 与当前分支，明确推送目标，不假定 origin/main；推送目标仓当前发布提交，等待普通 push/PR 的校验成功。避免 `git push --all`、`--tags`、`--recurse-submodules=on-demand` 扩大范围。主仓发布前核实 CI 初始化的 proto/stick gitlink 对应内容可在其远程取得。
5. **可选构建干跑。** fly-ruler 支持 `build-wheels.yml` 的 `workflow_dispatch`：指定待发布 ref、`version=vX.Y.Z` 与可选 `platforms`。它只构建/验收，不上传；不能代替普通分支的工作区门禁。运行远程工作流也需要本次授权。proto/stick 是否支持干跑以当前工作流为准，不套用主仓入口。
6. **打标签并发布。** 确认目标版本一致、普通 CI 全绿、发行提交含所有修复，且本地/远程不存在这个版本标签或注册表版本。在实际所属仓执行 `git tag -a vX.Y.Z -m "vX.Y.Z"`，再 `git push <remote> vX.Y.Z`。tag 推送会触发公开上传。只准备时停在可审阅的提交与产物，不创建或推送发布 tag。
7. **跟踪各发布作业。** 用 `gh run list --repo <owner/repo> --workflow <workflow>` 定位目标 tag 的 run，用 `gh run view` / `gh run watch` 核验工作区、构建、隔离验收及上传作业。正常结果才记发布成功；失败时查看具体 job 日志，保留已成功上传的产物。不以删除标签、重指标签或循环上传来试错。
8. **发布后安装核对。** 分别核查 PyPI、GitHub Release，proto 再核查 crates.io。在干净环境从公开索引安装明确版本，确认导入路径来自 site-packages，运行最小实际任务。fly-ruler 用已发布包跑主线十步与 Recorder→Loader；Graph/Plot 从同一已安装 wheel 验证包内网页资源、服务启动与真实数据；Graph 再验证 fr-graph，Plot 不提供 CLI。proto 核查服务、Web、MSFS 与版本安装脚本；stick 做导入/构造及无硬件契约，有设备才声称真机通过。将 run URL、版本页、安装结果与未测范围回写相关 Itemark，更新父事项的下一步。

## 发布中容易遗漏的条件

- PyPI Trusted Publishing 需要目标仓对应的 `pypi` Environment、正确 workflow 文件名与项目配置，作业需要 `id-token: write`；不要改成提交或输出长期令牌。proto 的 crates.io 还需要本仓 `CARGO_REGISTRY_TOKEN`，MSFS 构建需要当前工作流指定的 SDK 缓存。
- fly-ruler 的五平台为 Linux x86_64/arm64、macOS x86_64/arm64、Windows x86_64；Linux 正式构建基线 manylinux 2.28。上游没有 macOS Intel JAX wheel 时，验收可能明确跳过 JAX，不能报告五平台三后端全部实测。
- 发布阶段必须验收最终产物；本地 editable 源码回归不能代替干净 wheel 安装。fly-ruler 复用包内 `tests/release/` 验收程序；proto/stick 当前没有同等隔离安装程序时，在新环境做导入与最小实际任务核对，准确区分本地源码测试、矩阵构建和公开安装结果。无需为此再建打包脚本。
- 已上传的 PyPI/crates.io 版本不可覆盖。proto 的当前工作流会查询已存在版本并跳过上传；这不证明本轮新源码已发布。发布后代码修复用新版本；发布前构建干跑失败可在新提交重跑，不用移动公开 tag。
- 仅把工作区必要的源码 gitlink 推到远程；viz 或其他独立仓若含大文件被拒绝，不因此改写历史或阻塞不依赖它的发行，更不在发布任务中擅自强推。
