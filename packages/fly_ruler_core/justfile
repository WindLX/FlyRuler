# FlyRuler Core - Justfile
# 用于 Rust + Python (PyO3/Maturin) 项目

set shell := ["bash", "-c"]

# 默认任务
default: help

# 显示所有可用任务
help:
    @just --list

# ============================================================
# 初始化和设置
# ============================================================

# 初始化虚拟环境并安装依赖
setup:
    echo "Synchronizing project dependencies..."
    uv sync --extra jax --extra casadi
    echo "✓ Setup complete!"

# 显式安装 CUDA 12 JAX；常规开发与 CI 始终使用 CPU extra
setup-jax-cuda12:
    uv sync --extra casadi --extra jax-cuda12

# 显式安装 CUDA 13 JAX
setup-jax-cuda13:
    uv sync --extra casadi --extra jax-cuda13

# 更新所有依赖
update-deps:
    echo "Updating all dependencies..."
    uv lock --upgrade
    echo "Syncing updated dependencies..."
    uv sync --extra jax --extra casadi
    echo "✓ Dependencies updated!"

# ============================================================
# 编译和安装
# ============================================================

# 编译 Rust 代码为 Python 扩展（开发模式）
build-dev:
    echo "Building extension module in development mode..."
    uv run maturin develop --release
    echo "✓ Build complete!"

# 编译 Rust 代码（仅库，不安装）
build:
    cargo build --release

# 完整重新编译
build-clean: clean build

# ============================================================
# 测试
# ============================================================

# 运行 Python 单元测试
test-python: build-dev
    echo "Running Python tests..."
    JAX_PLATFORMS=cpu XLA_PYTHON_CLIENT_PREALLOCATE=false JAX_ENABLE_X64=true uv run --extra jax --extra casadi pytest python/tests -v

# 运行 native/C++/PX4 codegen 测试
test-codegen: build-dev
    uv run --extra casadi pytest python/tests/codegen -v

# 运行 native codegen 示例
example-codegen: build-dev
    uv run --extra casadi python python/examples/codegen_demo.py

# 运行 Rust 单元测试
test-rust:
    echo "Running Rust tests..."
    cargo test --lib --all-features -- --test-threads=1

# 运行所有集成测试
test-integration: build-dev
    echo "Running integration tests..."
    uv run pytest python/tests/integration -v

# 运行所有测试（Rust + Python）
test: test-rust test-python
    echo "✓ All tests passed!"

# 测试覆盖率
test-coverage: build-dev
    echo "Generating test coverage..."
    uv run pytest python/tests --cov=fly_ruler_core --cov-report=html --cov-report=term
    echo "Coverage report generated in htmlcov/index.html"

# ============================================================
# 代码质量
# ============================================================

# 代码格式化
fmt:
    echo "Formatting Rust code..."
    cargo fmt --all
    echo "Formatting Python code..."
    uv run ruff format python/
    echo "✓ Formatting complete!"

# 代码检查 (Lint + 格式 + 类型检查)
check: check-rust check-python
    echo "✓ All checks passed!"

# Rust 代码检查
check-rust:
    echo "Checking Rust code..."
    cargo fmt --all -- --check
    cargo clippy --all-features -- -D warnings

# Python 代码检查
check-python:
    echo "Checking Python code..."
    uv run ruff check python/
    uv run ruff format python/ --check
    uv run mypy

# 修复自动可修复的 linting 问题
fix:
    echo "Fixing Rust code..."
    cargo fmt --all
    echo "Fixing Python code..."
    uv run ruff check --fix python/
    uv run ruff format python/
    echo "✓ Fixes applied!"

# ============================================================
# 文档
# ============================================================

# 生成 Rust 文档
docs:
    cargo doc --no-deps --document-private-items --release
    echo "Documentation generated in target/doc/"

# 在浏览器中打开文档
docs-open: docs
    cargo doc --no-deps --document-private-items --release --open

# ============================================================
# 打包和发布
# ============================================================

# 构建 wheel 包
build-wheel: clean
    echo "Building wheel..."
    uv run maturin build --release
    echo "✓ Wheel built in target/wheels/"

# 构建 wheel 包（并行多版本）
build-wheels:
    echo "Building wheels for multiple Python versions..."
    uv run maturin build --release --manylinux auto

# 发布到 TestPyPI
publish-testpypi: build-wheel
    echo "Publishing to TestPyPI..."
    uv run twine upload --repository testpypi target/wheels/*

# 发布到 PyPI
publish: build-wheel
    echo "Publishing to PyPI..."
    uv run twine upload target/wheels/*

# ============================================================
# 清理
# ============================================================

# 清理构建产物和缓存
clean:
    echo "Cleaning build artifacts..."
    cargo clean
    find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
    find . -type d -name .pytest_cache -exec rm -rf {} + 2>/dev/null || true
    find . -type d -name .mypy_cache -exec rm -rf {} + 2>/dev/null || true
    find . -type f -name '*.pyc' -delete 2>/dev/null || true
    find . -type f -name '.DS_Store' -delete 2>/dev/null || true
    rm -rf build/ dist/ *.egg-info/ htmlcov/ .coverage
    echo "✓ Cleanup complete!"

# 完整清理（包括虚拟环境）
clean-all: clean
    echo "Removing virtual environment..."
    rm -rf .venv
    echo "✓ Full cleanup complete!"

# ============================================================
# 实用工具
# ============================================================

# 显示项目信息
info:
    @echo "FlyRuler Core - Project Information"
    @echo "====================================="
    @cargo --version
    @rustc --version
    @uv --version
    @echo ""
    @echo "Python version:"
    @uv run python --version

# 进入 Python REPL
repl: build-dev
    uv run python

# 运行特定的 Rust 测试
test-rust-one TEST:
    cargo test --lib {{TEST}} -- --nocapture --test-threads=1

# 运行特定的 Python 测试
test-python-one TEST: build-dev
    uv run pytest {{TEST}} -v

# 开发工作流：快速编译、测试、检查
dev: fmt test-rust check-python
    echo "✓ Development checks complete!"

# 预提交检查
pre-commit: check test
    echo "✓ Ready to commit!"
