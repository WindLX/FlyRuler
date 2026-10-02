# FlyRuler 工作区入口；各组件的实现命令由所属 justfile 管理。
set shell := ["bash", "-c"]

# 分组验证复用已安装环境，不在运行检查时重建或裁剪依赖。
export UV_NO_SYNC := "1"

# 按用途查看日常命令；组件细项仍可直接运行，但不进入此列表。
default:
    @just --list

# 显式初始化子模块源码，不建立各 SDK 的独立环境。
[group("1 环境")]
bootstrap:
    git submodule update --init --recursive

# 安装基础四件套及开发工具，不安装 JAX、模型、RL 或 SDK。
[group("1 环境")]
setup:
    cd packages/fly_ruler && just setup

# 基础环境增加 CPU JAX。
[group("1 环境")]
setup-jax:
    cd packages/fly_ruler && just setup-jax

# 文档读取 proto/fly_stick 源码；尚未初始化时先运行 bootstrap。
# 建立共享包、模型、RL、CPU JAX、Graph/Plot 与文档的开发环境。
[group("1 环境")]
setup-dev:
    cd packages/fly_ruler && just setup-dev
    cd docs && just setup

# 格式化默认开发范围；SDK 与 Godot 使用各自目录的 fmt。
[group("2 验证")]
fmt:
    cd packages/fly_ruler && just fmt
    cd packages/fly_ruler_rl && just fmt
    cd models/fr_quad && just fmt
    cd models/fr_gtm && just fmt
    cd models/fr_f16 && just fmt
    cd models/fr_evtol && just fmt
    cd docs && just fmt

# 默认静态检查；不运行独立 SDK 或 Godot 检查。
[group("2 验证")]
check: check-packages check-models check-toolkit check-docs

# 默认回归；需要 setup-dev 环境，SDK 与 Godot 显式选择。
[group("2 验证")]
test: test-packages test-models test-toolkit test-docs

# Rust/core/std、发行脚本与 RL；工具检查由 check-toolkit 承担，避免重复。
[group("2 验证")]
check-packages:
    cd packages/fly_ruler && just check-rust check-python check-release
    cd packages/fly_ruler_rl && just check

# 实现回归与已交付示例；工具测试由 test-toolkit 承担。
[group("2 验证")]
test-packages:
    cd packages/fly_ruler && just test-rust test-python test-examples
    cd packages/fly_ruler_rl && just test

# 四个官方模型的静态检查。
[group("2 验证")]
check-models: check-quad check-gtm check-f16 check-evtol

# 四个官方模型的回归测试。
[group("2 验证")]
test-models: test-quad test-gtm test-f16 test-evtol

# Graph 与 Plot 的前端、服务端静态检查。
[group("2 验证")]
check-toolkit: check-graph check-plot

# Graph 与 Plot 的服务端与界面回归。
[group("2 验证")]
test-toolkit: test-graph test-plot

# 文档生产构建、内容检查与自动参考漂移；不写生成页面。
[group("2 验证")]
check-docs:
    cd docs && just check
    cd docs && uv run fr-docs api-drift

# 文档完整门禁，包括图示和教学片段。
[group("2 验证")]
test-docs:
    cd docs && uv run python -m unittest discover -s tests
    cd docs && just test

# 独立 SDK 环境的静态检查；先在各自目录 setup。
[group("3 显式环境")]
check-sdk: check-proto check-px4 check-stick

# 独立 SDK 环境的测试；硬件敏感部分按组件说明准备。
[group("3 显式环境")]
test-sdk: test-proto test-px4 test-stick

# Godot 静态检查，需要显式准备可视化环境。
[group("3 显式环境")]
check-viz-sensitive:
    cd toolkit/fly-ruler-viz && just check

# Godot 回归，需要显式准备可视化环境。
[group("3 显式环境")]
test-viz-sensitive:
    cd toolkit/fly-ruler-viz && just test

# Godot 构建，不属于默认四件套 wheel。
[group("3 显式环境")]
build-viz-sensitive:
    cd toolkit/fly-ruler-viz && just build

# 从干净 staging 构建 Graph/Plot，准备 wheel 数据。
[group("4 构建与交付")]
build-tools:
    cd packages/fly_ruler && just build-tools

# 构建本机完整四件套 wheel；发行 Linux 基线用包内 build-wheel-manylinux。
[group("4 构建与交付")]
build:
    cd packages/fly_ruler && just build

# 验收本地 wheel；相对路径以当前工作目录解析。
[group("4 构建与交付")]
verify-wheel wheel:
    cd packages/fly_ruler && just verify-wheel {{quote(absolute_path(wheel))}}

# 本地默认范围的提交前验证，不执行 Git 或发布操作。
[group("4 构建与交付")]
pre-commit: check test

# 下列组件转发保留最窄验证能力，不占日常列表。

[private]
check-core:
    cd packages/fly_ruler && just check-rust check-python-core

[private]
test-core:
    cd packages/fly_ruler && just test-rust test-python-core

[private]
check-std:
    cd packages/fly_ruler && just check-python-std

[private]
test-std:
    cd packages/fly_ruler && just test-python-std

[private]
check-rl:
    cd packages/fly_ruler_rl && just check

[private]
test-rl:
    cd packages/fly_ruler_rl && just test

[private]
check-proto:
    cd packages/fly_ruler_proto && just check

[private]
test-proto:
    cd packages/fly_ruler_proto && just test

[private]
check-px4:
    cd packages/fly_ruler_px4 && just check

[private]
test-px4:
    cd packages/fly_ruler_px4 && just test

[private]
check-stick:
    cd packages/fly_stick && just check

[private]
test-stick:
    cd packages/fly_stick && just test

[private]
check-quad:
    cd models/fr_quad && just check

[private]
test-quad:
    cd models/fr_quad && just test

[private]
check-gtm:
    cd models/fr_gtm && just check

[private]
test-gtm:
    cd models/fr_gtm && just test

[private]
check-f16:
    cd models/fr_f16 && just check

[private]
test-f16:
    cd models/fr_f16 && just test

[private]
check-evtol:
    cd models/fr_evtol && just check

[private]
test-evtol:
    cd models/fr_evtol && just test

[private]
check-graph:
    cd packages/fly_ruler/graph && just check

[private]
test-graph:
    cd packages/fly_ruler/graph && just test

[private]
check-plot:
    cd packages/fly_ruler/plot && just check

[private]
test-plot:
    cd packages/fly_ruler/plot && just test
