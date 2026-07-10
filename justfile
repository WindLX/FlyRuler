# FlyRuler RL - Justfile
# 用于 Python 强化学习环境接口项目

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

# 运行特定测试文件
test-one TEST:
    uv run pytest {{TEST}} -v

# 测试覆盖率
test-coverage:
    echo "Generating test coverage..."
    uv run pytest tests/ --cov=fly_ruler_rl --cov-report=html --cov-report=term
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
    uv run ruff check src/ tests/
    uv run ruff format src/ tests/ --check

# 类型检查
check-types:
    echo "Running type check..."
    uv run mypy src/ tests/

# 自动修复问题
fix:
    echo "Auto-fixing issues..."
    uv run ruff check src/ tests/ --fix
    uv run ruff format src/ tests/
    echo "✓ Fixes applied!"

# 预提交检查
pre-commit: check test
    echo "✓ Ready to commit!"
