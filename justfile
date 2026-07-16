# FlyRuler Std - Justfile
# 用于 Python 标准库项目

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
    uv sync --all-extras
    echo "✓ Setup complete!"

# 更新所有依赖
update-deps:
    echo "Updating all dependencies..."
    uv lock --upgrade
    echo "Syncing updated dependencies..."
    uv sync --all-extras
    echo "✓ Dependencies updated!"

# ============================================================
# 测试
# ============================================================

# 运行所有测试
test:
    echo "Running all tests..."
    uv run pytest tests/ -v
    echo "✓ All tests passed!"

# 运行 libs 测试
test-libs:
    echo "Running libs tests..."
    uv run pytest tests/libs/ -v

# 运行 blocks 测试
test-blocks:
    echo "Running blocks tests..."
    uv run pytest tests/blocks/ -v

# 运行 runtime 测试
test-runtime:
    echo "Running runtime tests..."
    uv run pytest tests/runtime/ -v

# 运行 codegen 测试
test-codegen:
    echo "Running codegen tests..."
    uv run pytest tests/codegen/ -v

# 运行特定测试文件
test-one TEST:
    uv run pytest {{TEST}} -v

# 测试覆盖率
test-coverage:
    echo "Generating test coverage..."
    uv run pytest tests/ --cov=fly_ruler_std --cov-report=html --cov-report=term
    echo "Coverage report generated in htmlcov/index.html"

# ============================================================
# 代码质量
# ============================================================

# 代码格式化
fmt:
    echo "Formatting Python code..."
    uv run ruff format src/ tests/
    echo "✓ Formatting complete!"

# 代码检查 (Lint + 格式 + 类型检查)
check: check-lint check-types
    echo "✓ All checks passed!"

# Lint 检查
check-lint:
    echo "Checking Python code..."
    uv run ruff check src/ tests/ examples/
    uv run ruff format src/ tests/ examples/ --check

# 类型检查
check-types:
    echo "Running type check..."
    uv run mypy src/ tests/ examples/

# 修复自动可修复的 linting 问题
fix:
    echo "Fixing Python code..."
    uv run ruff check --fix src/ tests/ examples/
    uv run ruff format src/ tests/ examples/
    echo "✓ Fixes applied!"

# ============================================================
# 示例
# ============================================================

# 运行 recorder 示例
example-recorder:
    echo "Running recorder examples..."
    uv run python examples/recorder_examples.py

# 运行 codegen 示例
example-codegen:
    echo "Running codegen demo..."
    uv run python examples/codegen_demo.py

# 运行 rotation-matrix SO3 刚体示例
example-rotation-matrix:
    uv run python examples/rotation_matrix_6dof.py

# ============================================================
# 清理
# ============================================================

# 清理构建产物和缓存
clean:
    echo "Cleaning build artifacts..."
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
    @echo "FlyRuler Std - Project Information"
    @echo "====================================="
    @uv --version
    @echo ""
    @echo "Python version:"
    @uv run python --version
    @echo ""
    @echo "Installed packages:"
    @uv run pip list | grep -E "(fly-ruler|casadi|jax|polars)"

# 进入 Python REPL
repl:
    uv run python

# 开发工作流：格式化 + 测试
dev: fmt test
    echo "✓ Development checks complete!"

# 预提交检查
pre-commit: check test
    echo "✓ Ready to commit!"
