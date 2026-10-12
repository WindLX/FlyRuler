# 工作区总入口。单组件开发直接进入其目录运行 just。
set shell := ["bash", "-c"]
# 校验只使用现有共享环境，避免 uv run 隐式同步裁剪已装的模型/后端。
# setup/setup-dev 内的显式 uv sync 仍会按锁文件准备依赖。
export UV_NO_SYNC := "1"

# 不指定命令时显示用途；细项也可以按名称直接调用。
default:
    @just --list

# 安装 core/std 及开发工具到根 .venv，不初始化 SDK，也不装模型/RL/前端依赖。
# extra 可省略；setup torch 装 PyTorch，setup jax 装 CPU JAX。
# 安装基础 Python 环境，可选 PyTorch 或 JAX extra。
setup extra="":
    cd packages/fly_ruler && just setup {{quote(extra)}}

# 准备共享包、四模型、RL、CPU JAX、Graph/Plot 前端和文档开发依赖。
# 需要 Node/pnpm/Deno；文档读取 proto/stick 源码，先显式初始化这两个子模块。
# 准备共享包、模型、工具和文档开发环境。
setup-dev:
    cd packages/fly_ruler && just setup-dev
    cd packages/fly_ruler/graph && just setup
    cd packages/fly_ruler/plot && just setup
    cd docs && just setup

# 就地格式化共享 Python/Rust、四模型、Graph/Plot 和文档源码。
# 会修改文件；SDK 和 Godot 请进入各自目录运行 fmt。
# 格式化共享源码、模型、工具与文档。
fmt:
    cd packages/fly_ruler && just fmt
    cd packages/fly_ruler_rl && just fmt
    for model in fr_quad fr_gtm fr_f16 fr_evtol; do (cd models/$model && just fmt) || exit; done
    cd packages/fly_ruler/graph && just fmt
    cd packages/fly_ruler/plot && just fmt
    cd docs && just fmt

# 聚合四个 check-* 校验入口；包含 lint、类型、文档生产构建和 API 漂移。
# 先准备 setup-dev 环境；不执行独立 SDK 或 Godot 校验。
# 执行共享范围四项静态校验。
check: check-packages check-models check-toolkit check-docs check-ci

# 聚合四个 test-* 回归入口；实现、示例、模型、工具及文档片段均在范围内。
# 需要 setup-dev，文档图示检查另需 Chromium；SDK/Godot 仍显式进入。
# 执行共享范围四项回归。
test: test-packages test-models test-toolkit test-docs test-ci

# 构建本机 core/std Python wheel，产物写主仓 dist/。
# 本机平台标签由 Maturin 决定；Linux 发布基线由 tag CI 的 manylinux 2.28 构建。
# Graph/Plot 独立，在各自目录 just build，产物不进入 Python wheel。
# 构建本机 Python wheel。
build:
    cd packages/fly_ruler && just build

# 提交前依次执行共享范围 check 和 test，不执行 Git 操作或上传。
# 普通分支 push/PR 触发 CI 校验；v 版本 tag 的发布流程再次验证后发布。
# 提交前完成共享范围检查与测试。
pre-commit: check test

# 独立校验入口；SDK 与 Godot 始终显式进入。
# Rust、core/std 类型与 lint、发行验收程序以及 RL 静态检查。
# 复用根 .venv；Graph/Plot 由 check-toolkit 单独覆盖，避免重复。
# 检查 core/std、Rust、发行验收程序与 RL。
check-packages:
    cd packages/fly_ruler && just check
    cd packages/fly_ruler_rl && just check

# Rust/core/std、教学示例、Python 包结构与 RL 回归；不接硬件 SDK。
test-packages:
    cd packages/fly_ruler && just test
    cd packages/fly_ruler_rl && just test

# 汇总三个发布包的版本一致性校验：fly-ruler 的 19 处来源、proto 的协议版本面、stick 的四处声明。
# 只读，不改文件；发布 tag 的校验（build-wheels 的 version job）与 fly-ruler 使用同一脚本。
# 需要已初始化的 proto/stick 子模块。
# 校验 fly-ruler、proto 与 stick 的版本一致。
check-versions:
    cd packages/fly_ruler && just _check-version
    cd packages/fly_ruler_proto && just _check-version
    cd packages/fly_stick && just _check-version

# 逐一校验 quad/GTM/F16/eVTOL；任一模型失败立即停止。
check-models:
    for model in fr_quad fr_gtm fr_f16 fr_evtol; do (cd models/$model && just check) || exit; done

# 四个官方模型的数值与工程回归；使用共享模型依赖，失败立即停止。
test-models:
    for model in fr_quad fr_gtm fr_f16 fr_evtol; do (cd models/$model && just test) || exit; done

# Graph/Plot 的前端、服务端与安装器测试代码静态检查。
# 需要两个工具各自已安装的 pnpm 依赖和 Deno。
# 检查 Graph/Plot 与安装器测试代码。
check-toolkit:
    cd packages/fly_ruler/graph && just check
    cd packages/fly_ruler/plot && just check
    uv run --no-sync ruff check packages/fly_ruler/tests/tools
    uv run --no-sync ruff format --check packages/fly_ruler/tests/tools

# Graph/Plot 查询/UI 回归和安装、升级、卸载的本地 fixture 测试。
# fixture 隔离安装目录，不下载正式 Release，不修改用户现有工具。
test-toolkit:
    cd packages/fly_ruler/graph && just test test-browser
    cd packages/fly_ruler/plot && just test
    uv run --no-sync pytest packages/fly_ruler/tests/tools

# 文档生产构建、格式/类型/正文/链接/API 注释及参考漂移；不写 API 页面。
# 文档使用独立 docs/.venv 和锁文件，需 proto/stick 的文档事实源。
# 检查文档构建、内容、链接与 API 漂移。
check-docs:
    cd docs && just check
    cd docs && uv run fr-docs api-drift

# 文档工具单测与完整门禁：图示裁切、真实教学源执行和 API 内容漂移。
# 需要 Chromium 和已安装 core/std 的共享解释器。
# 执行文档单测、图示、教学源和漂移回归。
test-docs: check-docs _test-docs-runtime

# 与 check-docs 共用依赖节点，pre-commit 中不重复构建、静态检查或 API 漂移。
# 独立 test-docs 仍先完成 check-docs；每项门禁在同一次根 just 调用中只运行一次。
_test-docs-runtime:
    cd docs && uv run python -m unittest discover -s tests
    cd docs && just _diagrams _snippets

# 显式校验 proto/PX4/stick；先在各自目录 setup，环境不与根 .venv 混用。
check-sdk:
    for sdk in fly_ruler_proto fly_ruler_px4 fly_stick; do (cd packages/$sdk && just check) || exit; done

# 显式测试 proto/PX4/stick；硬件/平台前提以各 SDK justfile 和说明为准。
test-sdk:
    for sdk in fly_ruler_proto fly_ruler_px4 fly_stick; do (cd packages/$sdk && just test) || exit; done

# 显式 Godot 静态检查；需要可视化子仓的引擎与资源环境。
check-viz-sensitive:
    cd toolkit/fly-ruler-viz && just check

# 显式 Godot 回归；不进入默认 Python 包或工具测试。
test-viz-sensitive:
    cd toolkit/fly-ruler-viz && just test

# 显式构建 Godot 可视化，产物/前置条件由可视化子仓管理。
build-viz-sensitive:
    cd toolkit/fly-ruler-viz && just build

# 本地校验远程轻量 CI 的范围判断源码，不安装 GitHub 工具。
check-ci:
    uv run --no-sync ruff check .github/scripts
    uv run --no-sync ruff format --check .github/scripts

# 验证文档/工具/Python/Rust/记录改动不会误触发全量运行。
test-ci:
    python3 -m unittest discover -s .github/scripts
