---
id: IM-61
kind: work
group: workspace
title: 完成fly-ruler多平台验收与正式发行
status: done
completion_note: 五平台发行完成：tag v0.1.0 指向 1eaeb79，Release run 37083955963 全绿（工作区验收、五平台 wheel 隔离校验、sdist、五平台工具包、publish-pypi、github-release）；PyPI fly-ruler 0.1.0 与 GitHub Release v0.1.0 均已上线，干净环境安装 PyPI 包跑通文档首个任务的三后端与 Parquet 回读。
completion_evidence: Release run https://github.com/WindLX/FlyRuler/actions/runs/37083955963（workspace/publish-pypi/github-release success）；PyPI https://pypi.org/project/fly-ruler/0.1.0/（5 wheel + sdist）；GitHub Release https://github.com/WindLX/FlyRuler/releases/tag/v0.1.0（16 资产）；main CI run 37080027765 success；干净 venv 复现：uv venv --python 3.12 + pip install fly-ruler[jax]==0.1.0 + examples/mainline/hybrid_system.py --backend all → numpy/casadi/jax 全通过。
parent: IM-1
depends_on:
- IM-12
merged_from:
- IM-26
- IM-27
- IM-55
---

## 目标

统一接续原IM-26/27/55：收尾Python-only core/std发行与独立Graph/Plot工具分发，完成五平台真实验收，并在用户授权实际发布后核实账号条件、推送版本tag及发布PyPI/GitHub Release。共同版本保持0.1.0，Graph/Plot不进入Python wheel。

## 验收

Linux及其他四平台取得实际构建/隔离安装和工具数据/资源验证证据，准确报告未覆盖能力；Python包保留类型和全部模板，工具用户空间安装/升级/卸载有效。普通push/PR只校验，v版本tag先验收再发布。实际发布获用户授权且账号条件可用；上传后新环境安装可核。本地构建、静态工作流或未运行的平台均不等同于发布成功。

## 当前下一步

本事项已完成并归档。原下一步与能力边界保留在历史进展；新需求或环境敏感验证以独立事项接续，不重新打开已交付范围。

## 进展

### IM-26 — 验证其他四个平台的统一发行包

2026-10-01：构建与验收工作流已在主仓本地准备。本轮未推送、未运行托管 CI。

### IM-27 — 确认条件并正式发布fly-ruler

2026-10-01：发行元数据、MIT 与第三方声明及 Linux wheel 已准备，实际发布后置。

### IM-55 — 拆分Python包与Graph Plot工具发行流程

2026-10-02：用户明确要求Python包与Graph/Plot拆分，删除third-party并重新审视scripts。现有工具installer只复制本地产物；maturin可直接构建Python包。build_wheel.py和compile_tool.ts当前串联wheel与Deno工具构建，删除必须同步justfile/元数据/验收与CI。proto install-msfs.sh已有latest/version、用户安装、卸载及数据保留规范，Graph/Plot只借鉴必要子集。历史IM-10/11/12/36结论保留为旧发行范围证据，不冒充新流程验收。
用户已确认工程范围。Python core/std manylinux_2_28 wheel 完成 CPython 3.12/3.13/3.14 各自 pip/uv 六次隔离安装及 glibc 2.28 容器运行验收，压缩 2,524,291 字节、安装 7,505,206 字节，含 23 个模板。Graph/Plot 各自 just build 实际构建并验证前端与真实数据；POSIX 安装器 8 项 fixture 回归通过。用户要求删除 third-party 汇总与 NOTICE，已移除构建/安装/CI 对它们的依赖；依赖自身原有许可文件不改。证据：packages/fly_ruler/build/reports/python-release-split/final-evidence.json。其他平台工作流未实跑。
2026-10-02：主站文档已按新发行边界改写并过门禁——guide/installation.md（PyPI 主推 uv add fly-ruler，graph/plot 改为 GitHub 脚本安装）、quickstart.md 前提与入口、guide/components/graph.md 与 plot.md 的安装段，以及子仓 proto/fly_stick 的 PyPI 安装行；文档依赖 packages/fly_ruler/{graph,plot}/scripts/install.sh 的 --version/--prefix/--dir/--uninstall/--dry-run 参数面，改脚本需同步这三处文档。
最终源码另含IM-58矩阵重塑与IM-59 ss2tf修复；已重新构建到 dist/python-release-final/，保留旧候选。最终wheel压缩2,524,290字节、安装7,505,227字节，128项/23模板；sdist328,873字节/191项/23模板。六格与AlmaLinux8/glibc2.28运行完整通过（新增矩阵/姿态及传递函数系数断言，保留native/C++/bundle/batch/记录/SDK隔离）。证据：packages/fly_ruler/build/reports/python-release-final/final-evidence.json。已移除旧工具验收留下的HOME覆盖；Linux行为不变，其他平台仍未实测。
按Deno 2.9.7输出路径实现修正Windows临时可执行文件后缀，避免Deno追加.exe后找不到待移动文件；官方实现：https://raw.githubusercontent.com/denoland/deno/v2.9.7/cli/tools/compile.rs。无NOTICE要求；脚本卸载dry-run保持文件，八项fixture回归通过。
2026-10-02：普通push/PR只执行工作区校验；v版本tag验证统一版本后构建Python wheel/sdist及独立工具压缩包，PyPI Trusted Publishing与同次GitHub Release发布配置已准备。最新Linux两工具重新构建成功。无tag/push/upload；非Linux工作流和PyPI账号配置未实测。正文旧命令同步归IM-42，保留用户并行编辑。
最新Linux工具二进制再次完成临时目录smoke：Graph首页/health和真实artifact /api/system非空blocks通过；Plot首页/catalog及真实Parquet结构（两个batch）通过。之前真实Parquet曲线查询已通过，本次未重写用户数据或二进制。最终窄回归19项通过（catalog、authoring、extension、package contract、installer）。
2026-10-02：按用户要求合并IM-26/27/55，保留三份来源正文和证据，源条目自动归档。协调者复核当前范围、继承依赖IM-12和已完成/未实测状态，统一目标与验收后清除聚合待复核标记。
- 2026-10-02：按用户要求完成 fly-ruler 发布准备的工程侧：三包各有统一版本脚本（fly_ruler scripts/version.py 覆盖 14 处来源与工具 pin、proto scripts/version.py、fly_stick scripts/version.py），各自 justfile 暴露 version/set-version 并把只读校验并入 just check；根 justfile 新增 check-versions；build-wheels.yml 的 version job 改为调用 version.py check --expect "${RELEASE_VERSION}"，check-workspace.yml 新增版本一致性步骤；新增根 RELEASING.md 并同步 CONTRIBUTING/AGENTS/README 约定。本机 just build 产出 dist/fly_ruler-0.1.0-cp39-abi3-manylinux_2_34_x86_64.whl（just _verify-wheel 因宿主 glibc 2.34 触发 GLIBC_2.28 门槛，属预期）。一次性配置仍未创建：GitHub 仓库 environments total_count=0，PyPI 项目 fly-ruler 返回 404（尚无 pending publisher）。无 tag 推送、无上传。
- 2026-10-02：发行准备工程侧完成并复跑：三包 scripts/version.py（show/check/set）与包内版本门接入，根 just check-versions EXIT=0（0.1.0/0.4.0/0.1.2 一致）；build-wheels.yml 的 version job 改为 python3 packages/fly_ruler/scripts/version.py check --expect "${RELEASE_VERSION}"，check-workspace.yml 增加版本一致步骤；RELEASING.md 更新本机 wheel 证据与一次性配置清单；packages/fly_ruler just check、just test-examples（47 passed/3 skipped）与 docs just check/just test 全绿。仍缺人工配置（PyPI pending publisher 实测 404、gh environments total_count=0），未获授权打标签或上传。
- 2026-10-03：本地 packages/fly_ruler just test 的 Rust 阶段因并行未提交重构（fly_ruler/python 与 rust 下 16 个文件，state_defaults 贯通）链接失败：20 个 undefined symbol（PyGILState_Release、PyExc_BaseException 等），pyo3 开着 extension-module。对照实验：临时 worktree 在 HEAD 5da17bc 跑同命令 215 passed；脏树用全新 CARGO_TARGET_DIR 复跑仍 exit 101，故与版本脚本、文档、示例改动无关。决定不改他人文件，等重构收敛后复跑；已注册命令哨兵 watch-1 监测该批文件变干净。
- 2026-10-03：IM-60状态默认值修复已收敛：普通Rust测试入口216 passed，之前并行重构引出的libPython链接失败已通过把纯解码逻辑与FFI异常边界分离修复，无额外链接标志。最终新候选dist/state-defaults-release/fly_ruler-0.1.0-cp39-abi3-manylinux_2_28_x86_64.whl六格pip/uv（3.12/3.13/3.14）及普通用户glibc2.28全部通过，压缩1,983,742/安装5,029,653字节、23模板；证据packages/fly_ruler/build/reports/state-defaults-release/final-evidence.json。旧dist/python-release-final候选保留，但不包含本次初态修复。无tag/push/upload，其他平台与账号配置仍待后续。
- 2026-10-03：并行重构提交后（本地 424bcf5…2e12651）复跑 `cd packages/fly_ruler && just test` → EXIT=0：Rust `test result: ok. 216 passed; 0 failed`（此前脏树 20 个 undefined pyo3 符号已消失），`pytest tests/core tests/std tests/release` 875 passed / 4 skipped，`tests/examples` 47 passed / 3 skipped（跳过项为 native/C++/PX4 环境入口）。本地发行候选门禁至此全绿。
2026-10-03：发布前门禁连续暴露四处问题并修复推送：①check-workspace.yml 的 rustup 未装组件导致 cargo-fmt 缺失（ea81948，加 --component rustfmt --component clippy）；②graph/plot deno.lock 只记录 registry.npmmirror.com，CI deno 报 tarball URL 与 npmjs 原源不符（2fa9cfc，仅换主机名 605 处）；③docs api-drift 在 CI 与本机字节不一致（evtol/index.md、std/index.md、std/blocks/index.md、std/libs/index.md），根因是 public_surface.public_names() 无显式导出时沿用 griffe 的目录扫描顺序，已改为 sorted 并重新生成 docs/api（5cffbfe；docs just check、just test、16 项 unittest 全绿）；④fr_gtm just test 单进程跑完 tests/ 峰值 13.4 GB（backends 4.5 GB + reference 4.2 GB + system 6.3 GB 叠加）超出 16 GB runner，CI 报 exit 137 并取消整步，改为每个 tests/test_*.py 各起进程（7c20e87，本地 66 项通过，单文件峰值 6.3 GB）。
- 2026-10-03：首次正式 Release run 37067554503（tag v0.1.0 指向 434f1ca）暴露两处干净环境校验失败。macOS Intel 是上游缺口：`jax>=0.11.2` 在 macOS x86_64 无 jaxlib 轮子，verify_wheel.py 新增 `jax_skip_reason` 在该平台跳过 jax 校验并把跳过原因写进证据（9c01dd7）。
- 2026-10-03：Windows 原生验收又依次暴露三个真实产品缺陷并修复：①`CompilerSpec.verbosity` 默认 quiet，summary 级失败事件从不渲染，CMake 日志在被清理的临时目录里，用户与 CI 都看不到失败原因——`_CompilationReporter.event` 新增 `always` 开关，builder 的 cmake 失败事件强制输出（0b467b9）；②CMake 把带引号字符串里的反斜杠当转义，`D:\a\_temp\...` 报 Invalid character escape——`native.py` 新增 `cmake_path` 统一换算正斜杠，并让多配置生成器的产物不再落进 `<Config>` 子目录（CMakeLists 逐配置覆盖输出目录 + builder 多查一层），806c789；③wrapper.cpp 用 POSIX `ssize_t` 记录数组形状，MSVC 报 C2065/C2923 并因错误数超限停止，改用 `py::ssize_t`（cca2091）。
- 2026-10-03：build-wheels.yml 新增 `workflow_dispatch` 不发布干跑入口（输入 version/platforms；workspace 与 publish-pypi/github-release 仅 push 触发；被 skipped 的 needs 会连坐，故三个构建作业显式用 `always()`），配套 RELEASING.md「发布前干跑」小节（5eb3f86/292d23b）。干跑 37075644950（cca2091）全绿：version、python-sdist、五平台 tool-bundles、windows-x86_64 wheel 隔离校验 success；干跑 37074854258 的 macos-15-intel wheel 亦 success，证明 jax 跳过生效。
- 2026-10-03：发行闭环完成。tag `v0.1.0` 重指 `1eaeb79`（含全部 Windows 修复与「PyPI 上传以 workspace 门禁为前置」），Release run 37083955963 全绿：version、workspace 验收（just check + just test）、python-sdist、五平台 wheel 隔离安装校验（linux-x86_64/linux-arm64/macos-x86_64/macos-arm64/windows-x86_64）、五平台工具包、publish-pypi、github-release 全部 success。PyPI 项目 fly-ruler 0.1.0 上线（5 wheel + sdist，MIT，requires-python >=3.12）；GitHub Release v0.1.0 挂 16 个资产（含 install-graph.sh/install-plot.sh）。上传后独立核对：干净 venv 安装 `fly-ruler[jax]==0.1.0`（jax 0.11.2）跑通文档首个任务 `examples/mainline/hybrid_system.py --backend all`，numpy/casadi/jax 三后端十步与 Parquet 回读全部通过。

## 历史进展

归档时保留原下一步：已完成，无待办。遗留（不属于本条目验收范围）：toolkit/fly-ruler-viz 的未推送历史含 283.68 MB `libfly_ruler_proto_godot.so`，推送被 GitHub 拒绝，需用户决定是否改写历史或本地保留。
