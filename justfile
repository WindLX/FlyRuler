# Quadcopter Model - Justfile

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
    uv sync
    echo "✓ Setup complete!"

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

# ============================================================
# 代码质量
# ============================================================

# 代码格式化
fmt:
    echo "Formatting Python code..."
    uv run ruff format src/ tests/ examples/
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

# 运行自由落体示例
example-free-fall:
    echo "Running free-fall example..."
    uv run python examples/free_fall.py

# 检查模型拓扑、布局和生成代码接口
example-inspect:
    echo "Inspecting model layout..."
    uv run python examples/inspect_model.py

# 运行标称仿真并使用标准 Recorder 保存结果
example-simulate:
    echo "Running nominal simulation..."
    uv run python examples/simulate.py

# 运行简单扰动场景
example-disturbances:
    echo "Running disturbance scenarios..."
    uv run python examples/disturbances.py

# 使用标准 trim / linearize API
example-trim:
    echo "Running trim and linearization example..."
    uv run python examples/trim_linearize.py

# 对比 CasADi / NumPy / JAX 代码生成后端
example-backends:
    echo "Comparing CodeGen backends..."
    uv run python examples/backend_compare.py

# 运行全部无需外部设备的示例
test-examples: example-free-fall example-inspect example-simulate example-disturbances example-trim example-backends
    echo "✓ All examples passed!"

# ============================================================
# 清理
# ============================================================

# 清理构建产物和缓存
clean:
    echo "Cleaning build artifacts..."
    find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
    find . -type d -name .pytest_cache -exec rm -rf {} + 2>/dev/null || true
    find . -type f -name '*.pyc' -delete 2>/dev/null || true
    rm -rf build/ dist/ *.egg-info/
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
    @echo "Quadcopter Model - Project Information"
    @echo "========================================"
    @uv --version
    @echo ""
    @echo "Python version:"
    @uv run python --version
    @echo ""
    @echo "Installed packages:"
    @uv run pip list | grep -E "(fly-ruler|numpy|rtoml)"

# 进入 Python REPL
repl:
    uv run python

# 开发工作流：格式化 + 测试
dev: fmt test
    echo "✓ Development checks complete!"

# 预提交检查
pre-commit: check test
    echo "✓ Ready to commit!"
