"""干净源码树的 Graph 构建与测试入口依赖。"""

import subprocess
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[2]


def test_python_and_example_tests_prepare_web_assets_once() -> None:
    result = subprocess.run(
        ["just", "--dry-run", "_test-python", "test-examples"],
        cwd=PACKAGE,
        text=True,
        capture_output=True,
        check=True,
    )
    plan = result.stdout + result.stderr
    assert plan.count("cd graph && just build") == 1
    assert plan.count("cd plot && just build") == 1
    assert plan.index("cd graph && just build") < plan.index("pytest tests/core")
    assert plan.index("cd graph && just build") < plan.index("pytest tests/examples")


def test_browser_tests_build_packaged_web_first() -> None:
    result = subprocess.run(
        ["just", "--dry-run", "test-browser"],
        cwd=PACKAGE / "graph",
        text=True,
        capture_output=True,
        check=True,
    )
    plan = result.stdout + result.stderr
    assert plan.index("pnpm build") < plan.index(
        "python3 ../scripts/prepare_web.py graph"
    )
    assert plan.index("prepare_web.py graph") < plan.index("pnpm test:browser")


def test_wheel_build_selects_package_and_prepares_web_first() -> None:
    result = subprocess.run(
        ["just", "--dry-run", "build"],
        cwd=PACKAGE,
        text=True,
        capture_output=True,
        check=True,
    )
    plan = result.stdout + result.stderr
    assert plan.index("cd graph && just build") < plan.index(
        "uv build --package fly-ruler --wheel"
    )
