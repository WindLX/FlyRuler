"""真实文件闭包的资源准备与发行前缺失检测，不读取配置文本。"""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

_PACKAGE = Path(__file__).resolve().parents[2]


@pytest.fixture
def package(tmp_path: Path) -> Path:
    package = tmp_path / "packages/fly_ruler"
    (package / "scripts").mkdir(parents=True)
    shutil.copyfile(
        _PACKAGE / "scripts/prepare_web.py", package / "scripts/prepare_web.py"
    )
    shutil.copyfile(_PACKAGE / "build_backend.py", package / "build_backend.py")
    return package


def test_prepare_docs_replaces_stale_files_from_any_cwd(package: Path) -> None:
    source = package.parents[1] / "docs/.vitepress/dist"
    (source / "guide").mkdir(parents=True)
    (source / "index.html").write_text("home")
    (source / "guide/start.html").write_text("lesson")
    target = package / "python/fly_ruler_docs/_static"
    target.mkdir(parents=True)
    (target / "stale.html").write_text("old")
    subprocess.run(
        [sys.executable, str(package / "scripts/prepare_web.py"), "docs"],
        cwd=package.parent,
        check=True,
    )
    assert (target / "index.html").read_text() == "home"
    assert (target / "guide/start.html").read_text() == "lesson"
    assert not (target / "stale.html").exists()


def test_missing_build_preserves_previous_packaged_site(package: Path) -> None:
    target = package / "python/fly_ruler_docs/_static"
    target.mkdir(parents=True)
    (target / "index.html").write_text("previous site")
    result = subprocess.run(
        [sys.executable, str(package / "scripts/prepare_web.py"), "docs"],
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert "build-docs" in result.stderr
    assert (target / "index.html").read_text() == "previous site"


def test_distribution_gate_rejects_missing_docs_but_not_editable(package: Path) -> None:
    for directory in ("graph", "plot"):
        static = package / "python/fly_ruler_std/runtime" / directory / "_static"
        (static / "assets").mkdir(parents=True)
        (static / "index.html").write_text("home")
        (static / "assets/main.js").write_text("app")
    command = [
        sys.executable,
        "-c",
        "import build_backend; build_backend.check_web_assets()",
    ]
    result = subprocess.run(command, cwd=package, capture_output=True, text=True)
    assert result.returncode != 0
    assert "docs web assets missing" in result.stderr
    # 导入构建后端不要求先有网页，editable 钩子仍可被工具查询。
    subprocess.run(
        [sys.executable, "-c", "import build_backend"], cwd=package, check=True
    )
    static = package / "python/fly_ruler_docs/_static"
    (static / "assets").mkdir(parents=True)
    (static / "index.html").write_text("docs")
    (static / "assets/main.js").write_text("app")
    subprocess.run(command, cwd=package, check=True)
