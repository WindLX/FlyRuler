# 发布说明

本仓库用 GitHub Actions 发布 `fly-ruler`：推送 `v*.*.*` 形式的标签即触发 `.github/workflows/build-wheels.yml`，构建 Python wheel 与 sdist、Graph/Plot 独立二进制包，上传 PyPI 并创建 GitHub Release。日常 main 提交和 PR 由 `.github/workflows/check-workspace.yml` 按改动范围做轻量检查。完整数值与工程回归在本地 `just pre-commit` 完成；发布工作流核验同一提交已有成功的普通 push CI，不再为 tag 重跑全量工作区测试。最终 wheel、sdist 仍在发布构建中验收。

`fly_ruler_rl`、四个模型、工具包与 Godot 可视化不随本发行发布，各自有独立入口。ROS2 与 Studio 仍为实验组件，暂不发布；不进入 Python wheel、sdist 或 Graph/Plot 发布资产。

## 0.1.5 发行内容

- Windows native 的文件/资源复制、缓存、扩展加载及归档恢复统一处理长路径，无需开启系统长路径策略；CMake/MSVC 仍使用短工作区，扩展只发布一次。
- 缓存采用 `v2/<模型分组>/<kind>/<完整内容键>` 的并列布局，减少路径深度。构建失败保留已有缓存及诊断日志；新编译不自动迁移或删除旧缓存，首次 `reuse` 可冷构建，`readonly` 缺少 v2 时明确报未命中，只接受 schema 6 / layout_version 2，旧缓存及旧归档须从模型声明重新编译。
- native、native_batch、C++ 支持显式 `denormal_mode="flush_to_zero"`：支持的 x86_64 目标在实际计算线程临时启用 FTZ/DAZ，返回时恢复调用方控制位。默认 `inherit` 保持原行为；归档恢复非默认策略时使用相同 target。
- Python 包与工具统一为 0.1.5。本次只发布 Linux x86_64（manylinux 2.28）与 Windows x86_64 的 Python 包和 Graph/Plot 独立程序，不含 ROS2、Studio、FLEXOP 或两个安装脚本。

Windows 显式 `cache_policy="off"` 的 DLL 临时目录清理告警仍按 IM-224 跟踪；默认持久缓存不受此项影响。路径和缓存迁移说明见[代码生成与资源部署](docs/guide/components/core/05-codegen.md)，浮点策略见[编译策略](docs/guide/components/core/03-compile.md)。

## 0.1.4 发行内容

- CasADi 支持确定性的 Block SX/MX 策略，保留混合图与共享积分内核；native/C++/PX4 复用按依赖组织的 C 编译单元。
- 矩阵统一通过 `fr.math.matrix`、`fr.resource.matrix_table` 与普通矩阵运算声明，固定数据自动提取稀疏结构；旧 `sparse_pattern` / `sparse_matvec` 接口已删除。一维 linear 直接查询原节点，CasADi 静态通道在查询前预排，保留非线性调度的高阶导数。
- 数值字面量、默认值与资源共用资产登记和载荷策略。CasADi 派生目标支持 C++ 加载外置 NPZ 或原始数据只读链接；native/native_batch/C++ 默认外置，PX4 默认内嵌，避免把大表写成 C 数值初始化器。
- 新增 `observe_fn(t,x,xd,u,p)` 纯观测入口，贯通 NumPy/CasADi/JAX/Torch、native/batch、C++/PX4 导出和归档恢复；仅求输出依赖，不执行无关动力学、更新与 effects。
- native 一维 linear 固定矩阵表乘向量自动使用分块两节点乘积，不物化整张查询矩阵；保留查询、右端项和运行参数的高阶 AD。
- Windows native 修复 MSVC 宏冲突、长路径构建和扩展加载，外置/内嵌、scalar/batch 均有真实 Windows VM 验收入口。
- std 将固定 `StateSpace` 与调度 `LPVStateSpace` 分开，连续与离散组件均输出状态，并统一固定矩阵声明。
- Python 包与统一工具版本源为 0.1.4。本次本地发布覆盖 Linux x86_64（manylinux 2.28）与 Windows x86_64；ROS2、Studio、FLEXOP 和两个安装脚本不进入发行资产。

Windows 显式使用 `cache_policy="off"` 时，退出可能因 `.pyd` 仍被加载而输出临时目录清理告警，模型计算不受影响；默认持久缓存不走该清理路径。

使用与迁移见[矩阵与表达式](docs/guide/components/core/02-expressions.md)、[编译策略](docs/guide/components/core/03-compile.md)、[代码生成与资源部署](docs/guide/components/core/05-codegen.md)和[状态空间](docs/guide/components/std/05-linear.md)。

## 0.1.3 发行内容

- 表达式体以共享 DAG 保存，声明、查询分析、规范化与 artifact 持久化复用共享子图，减少重复构图、序列化和加载开销。
- `BuildLimits` 按实际 DAG 可达节点、依赖深度与累计新建节点设置声明预算；最终 IR 保留总量独立核对同一上限。阶段诊断沿用编译报告，进程内存限额由应用环境管理。
- 离散更新支持 `fr.next_step(..., sample_at="start" | "end")`；默认 `end` 保留原有时序。
- Python 包与 Graph/Plot 统一为 0.1.3。FLEXOP 是独立 Git/Python 工程，不进入本仓提交、uv 工作区或发行产物；ROS2 与 Studio 保持实验状态，不发布。

数学与接口见[声明预算指南](docs/guide/components/core/10-compilation-resources.md)和[共享 DAG 原理](docs/dev/components/core/15-compilation-resources.md)。

## 0.1.2 发行内容

- core 的 `fr.resource.interpolator(..., method="cubic")` 支持固定规则网格的多维、多输出、非等距 not-a-knot C² 张量积三次样条，统一各后端的值、坐标导数与首末片外推。
- 紧凑系数沿用现有 payload/artifact，资源准备聚合到 `codegen/resources.py`；CasADi/native 使用 MX 与批量局部读取，JAX 使用局部切片和可嵌套的解析 JVP。默认 linear 行为保留。
- 数学、嵌套 AD 与规模测量见 [backend lowering](docs/dev/components/core/09-backend-lowering.md) 和 [插值基准](docs/dev/components/core/13-interpolation-benchmarks.md)。Graph/Plot 与 Python 包同步为 0.1.2。

工作区 GTM 可显式选择 cubic，并公开无状态 `EngineLoads` 供连续反馈组合；GTM 仍独立于 `fly-ruler` 的发行，默认气动插值保持 linear。

## 一、改版本号

版本号只有一处入口：

```bash
cd packages/fly_ruler
just set-version 0.1.5
```

`scripts/version.py set` 会同步 19 处来源：`pyproject.toml`、`rust/Cargo.toml`、`rust/Cargo.lock`、根 `uv.lock`、`graph/`、`plot/` 与实验性 `studio/` 各自的 `package.json`、`deno.jsonc`、`deno.runtime.jsonc`、`version.json`，以及三个工具 `README.md` 里的安装示例。可用 `--dry-run` 只列文件，`--no-locks` 或 `--no-docs` 跳过对应来源。

改完按脚本提示刷新锁文件（`cargo metadata --manifest-path rust/Cargo.toml`、`uv lock`、`cd graph && pnpm install --lockfile-only`、`cd plot && pnpm install --lockfile-only`、`cd studio && pnpm install --lockfile-only`），再跑：

```bash
cd packages/fly_ruler && just check
just version          # 只读盘点全部版本来源与工具版本
just check-versions   # 仓库根目录，汇总 fly-ruler、proto、fly_stick 三包
```

`just check` 里的 `_check-version` 与发布工作流的 tag 校验调用同一个脚本，所以本地一致即 tag 一致。

## 二、本地门禁

发布前在本地跑完整核对；远程 CI 不替代这些回归：

```bash
just pre-commit
just check-versions
```

本机也可以先构建一次 wheel 观察产物：

```bash
cd packages/fly_ruler && just build
```

产物落在仓库根 `dist/`。`just build` 使用本机工具链，Maturin 根据产物实际依赖选择兼容标签；本机可能生成 `manylinux_2_34`。`just _verify-wheel <wheel>` 使用 `--profile local --python 3.12 --installer uv`，隔离验收安装、加载及功能，并记录实际 GLIBC 符号要求和检查缺失动态库，不把本机产物当作正式发布候选。

正式发布使用 `tests/release/verify_wheel.py --profile release`（默认模式），Linux 扩展引用的 GLIBC 符号必须不高于 2.28。CI 显式选择此模式，并在 manylinux 2.28 容器内构建：`manylinux_2_28` 承诺支持 GLIBC 2.28 及以上系统，`abi3` 只描述 Python ABI，不能代替系统动态库兼容性。引用 GLIBC 2.34 的扩展可以在较新本机正常运行，却不能履行 2.28 的发布承诺；详见 [PyPA 平台标签规范](https://packaging.python.org/en/latest/specifications/platform-compatibility-tags/#manylinux)。需要本地复现发布 wheel 时，在 `quay.io/pypa/manylinux_2_28_x86_64` 镜像内跑同样的 Maturin 参数。验收报告的 `verification_profile` 与 `maximum_glibc_allowed` 明确区分两种结果；本机验收成功不表示发布兼容性验收成功。

Linux 候选的隔离安装验收记录在 `packages/fly_ruler/build/reports/python-release-final/final-evidence.json`（wheel 压缩 2,524,290 字节、安装 7,505,227 字节、128 个文件、23 个模板，sdist 328,873 字节、191 个文件；CPython 3.12/3.13/3.14 各 pip 与 uv 共六个隔离环境，并在 AlmaLinux 8 / glibc 2.28 容器内运行）。该报告只覆盖 `linux-x86_64`，macOS 与 Windows 目前只有工作流定义，尚未在托管 CI 实跑。

### 无 Actions 额度时的本地发布

本地发布仍先执行完整 `just pre-commit` 和 `just check-versions`。Linux wheel 在 manylinux 2.28 容器中构建，Windows wheel 可交叉编译或在 Windows VM 构建；两者均使用 `tests/release/verify_wheel.py --profile release` 验收最终文件，Linux 追加 `verify_manylinux.py`。`verify_sdist.py` 核对 sdist。Graph/Plot 使用相同前端与运行时 staging 构建，两平台归档只包含独立程序和 `LICENSE`，交叉编译的 Windows 工具须在 Windows 中启动验收。

v0.1.4 与本次 v0.1.5 经用户授权以本地门禁替代普通远程 CI，不启动 Actions；发行提交使用 `[skip ci]`，工作流额外排除这两个版本的标签推送，仅推送该提交和精确版本标签。使用本机已配置的凭据上传经核对的 wheel/sdist：uv 上传配置使用 `uv publish`，`.pypirc` 配置使用 `twine upload --repository pypi`；由对应工具直接读取凭据。再通过 `gh release create` 上传同一批包与工具资产。不读取或复制凭据内容，不重新上传其他版本，不移动已公开的标签。发行状态与可定位的验证证据在 Itemark 记录中维护。

## 三、打标签

```bash
git tag -a v0.1.5 -m "v0.1.5"
git push origin v0.1.5
```

先推送发行提交到 main，等待该 SHA 的普通 CI 成功，再推送标签；发布门禁通过 GitHub Actions API 核验精确提交。标签必须与全部版本来源一致，否则 `version` job 会在其他 job 启动前失败。`fly-ruler` 的 tag 形如 `v0.1.5`，其中版本号不含前缀 `v`。

### 发布前干跑（不发布）

`build-wheels.yml` 也支持 `workflow_dispatch`：填 `version`（形如 `v0.1.5`）与可选的 `platforms`（如 `windows-x86_64,macos-x86_64`，留空表示全部），就能在不重指 tag 的前提下只跑构建与校验。干跑会跳过 `workspace` 作业（该作业仅核验普通 CI 结果），`publish-pypi` 与 `github-release` 在默认干跑中不执行。若要恢复尚未上传的标签，使用第八节的显式发布入口。

## 四、一次性配置

- PyPI：项目 `fly-ruler` 配置 Trusted Publishing（OIDC），授权仓库 `WindLX/FlyRuler`、工作流 `build-wheels.yml`、Environment `pypi`；仓库侧需要存在同名 `pypi` Environment。`publish-pypi` job 已声明 `id-token: write`，不使用长期令牌，也不需要 `PYPI_API_TOKEN` 之类的 secret。
- GitHub Release：`github-release` job 使用工作流自带的 `GITHUB_TOKEN`（`permissions: contents: write`），无需额外 secret。
- 两个子模块 `packages/fly_ruler_proto`、`packages/fly_stick` 的初始化由 `check-workspace.yml` 显式执行，发布前确认它们指向预期提交。

## 五、产物清单

| 产物 | 内容 |
| --- | --- |
| Python wheel ×5 | `fly_ruler-<版本>-cp39-abi3-<平台>.whl`，含 `fly_ruler_core`、`fly_ruler_std`、`py.typed`、类型声明与全部 codegen 模板，不含 Graph/Plot |
| sdist | `fly_ruler-<版本>.tar.gz`，内容由 `tests/release/verify_sdist.py` 校验 |
| `fr-graph-<平台>.tar.gz` / `.zip` | `fr-graph` 二进制与 `LICENSE` |
| `fr-plot-<平台>.tar.gz` / `.zip` | `fr-plot` 二进制与 `LICENSE` |

Graph/Plot 的 `scripts/install.sh` 仅用于源码树内的安装，不复制到发行目录，也不上传为 Release 附件。手动发行同样只上传上表中的包文件。

wheel 与工具包各覆盖五个平台：`linux-x86_64`、`linux-arm64`、`macos-x86_64`、`macos-arm64`、`windows-x86_64`；Linux 两个平台在 manylinux 2.28 容器内构建。

## 六、job 依赖

`workspace`（核验同一 SHA 的普通 push CI 已成功）→ `version`（tag 与全部版本来源比对）→ 并行的 `python-wheel`、`python-sdist`、`tool-bundles` → `publish-pypi` → `github-release`。wheel 构建后立即在干净环境用 CPython 3.12 + uv 跑 `tests/release/verify_wheel.py`（每个平台一组安装验收，不重复 pip/uv 与三个 Python 版本的组合），Linux 追加 `tests/release/verify_manylinux.py`；任何一步失败都不会进入上传与发布。普通 CI 使用依赖缓存，按 Python、Rust、toolkit、docs 范围运行；Itemark 记录改动只运行版本及 CI 范围回归，避免再次执行仿真测试。

## 七、发布后核对

确认 PyPI 的 `fly-ruler` 版本页出现新版本，GitHub Release 里本次目标平台的 wheel、sdist 与 Graph/Plot 工具包齐全，且没有 `install-graph.sh` 或 `install-plot.sh` 附件。已发布的版本号不能修改，PyPI 不接受覆盖同名文件；发现缺陷时提升版本重新发布。

## 八、恢复尚未上传的发行

如果标签源码已经正确，但发行验收工具有缺陷，先修正验收工具、完成本地回归并推送 main，等待轻量 CI 成功。不要删除或重指发行标签；通过 `build-wheels.yml` 的 `workflow_dispatch` 指定 `version=vX.Y.Z`、`publish=true`、`platforms` 留空来恢复。产品源码仍从既有标签检出，wheel 验收器从本次工作流提交单独检出；门禁要求标签提交和验收工具提交都已有成功的普通 CI。

此入口只用于尚未上传的发行；若 PyPI 已有该版本，则使用新版本号，不重复上传。默认 `publish=false` 仍是纯干跑。
