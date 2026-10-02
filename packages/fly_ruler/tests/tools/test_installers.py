"""用户安装器的本地 Release fixture 回归。"""

from __future__ import annotations

import os
import platform
import subprocess
import tarfile
from pathlib import Path

import pytest

PACKAGE = Path(__file__).resolve().parents[2]
TOOLS = ("graph", "plot")


def _asset_name(app: str) -> str:
    arch = {
        "x86_64": "x86_64",
        "AMD64": "x86_64",
        "aarch64": "arm64",
        "arm64": "arm64",
    }[platform.machine()]
    return f"{app}-linux-{arch}.tar.gz"


def _archive(path: Path, app: str, binary: bytes) -> None:
    root = path.parent / app
    root.mkdir(exist_ok=True)
    (root / app).write_bytes(binary)
    (root / "LICENSE").write_text("project license\n", encoding="utf-8")
    with tarfile.open(path, "w:gz") as output:
        output.add(root, arcname=app)


def _fake_curl(directory: Path) -> None:
    curl = directory / "curl"
    curl.write_text(
        "#!/usr/bin/env python3\n"
        "import os, shutil, sys\n"
        "args = sys.argv[1:]\n"
        "url = next(arg for arg in args if arg.startswith('https://'))\n"
        "open(os.environ['URL_LOG'], 'a', encoding='utf-8').write(url + '\\n')\n"
        "if os.environ.get('CURL_FAIL') == '1': raise SystemExit(22)\n"
        "shutil.copyfile(os.environ['FIXTURE_ARCHIVE'], args[args.index('-o') + 1])\n",
        encoding="utf-8",
    )
    curl.chmod(0o755)


@pytest.mark.parametrize("tool", TOOLS)
@pytest.mark.parametrize("install_option", ("--prefix", "--dir"))
def test_install_upgrade_and_uninstall_preserve_user_data(
    tmp_path: Path, tool: str, install_option: str
) -> None:
    app = f"fr-{tool}"
    installer = PACKAGE / tool / "scripts" / "install.sh"
    fake_bin = tmp_path / "fake-bin"
    fake_bin.mkdir()
    _fake_curl(fake_bin)
    archive = tmp_path / _asset_name(app)
    url_log = tmp_path / "urls.txt"
    _archive(archive, app, b"version one")
    prefix = tmp_path / "prefix"
    env = os.environ | {
        "PATH": f"{fake_bin}{os.pathsep}{os.environ['PATH']}",
        "URL_LOG": str(url_log),
        "FIXTURE_ARCHIVE": str(archive),
        "TMPDIR": str(tmp_path),
    }

    installed = subprocess.run(
        ["sh", str(installer), install_option, str(prefix)],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert installed.returncode == 0, installed.stdout + installed.stderr
    binary_dir = prefix / "bin" if install_option == "--prefix" else prefix
    executable = binary_dir / app
    assert executable.read_bytes() == b"version one"
    assert executable.stat().st_mode & 0o111
    assert "releases/latest/download/" + _asset_name(app) in url_log.read_text(
        encoding="utf-8"
    )

    _archive(archive, app, b"version two")
    upgraded = subprocess.run(
        [
            "sh",
            str(installer),
            "--version",
            "v2.3.4",
            install_option,
            str(prefix),
        ],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert upgraded.returncode == 0, upgraded.stdout + upgraded.stderr
    assert executable.read_bytes() == b"version two"
    assert "releases/download/v2.3.4/" + _asset_name(app) in url_log.read_text(
        encoding="utf-8"
    )

    (prefix / "simulation-data").mkdir()
    (prefix / "simulation-data" / "keep.txt").write_text("keep", encoding="utf-8")
    preview = subprocess.run(
        [
            "sh",
            str(installer),
            install_option,
            str(prefix),
            "--uninstall",
            "--dry-run",
        ],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert preview.returncode == 0, preview.stdout + preview.stderr
    assert executable.read_bytes() == b"version two"
    assert (prefix / "simulation-data" / "keep.txt").is_file()
    uninstalled = subprocess.run(
        ["sh", str(installer), install_option, str(prefix), "--uninstall"],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert uninstalled.returncode == 0, uninstalled.stdout + uninstalled.stderr
    assert not executable.exists()
    assert (prefix / "simulation-data" / "keep.txt").is_file()


@pytest.mark.parametrize("tool", TOOLS)
def test_download_failure_keeps_installed_binary_and_cleans_staging(
    tmp_path: Path, tool: str
) -> None:
    app = f"fr-{tool}"
    installer = PACKAGE / tool / "scripts" / "install.sh"
    fake_bin = tmp_path / "fake-bin"
    fake_bin.mkdir()
    _fake_curl(fake_bin)
    prefix = tmp_path / "prefix"
    binary_dir = prefix / "bin"
    binary_dir.mkdir(parents=True)
    executable = binary_dir / app
    executable.write_bytes(b"previous release")
    env = os.environ | {
        "PATH": f"{fake_bin}{os.pathsep}{os.environ['PATH']}",
        "URL_LOG": str(tmp_path / "urls.txt"),
        "FIXTURE_ARCHIVE": str(tmp_path / "missing.tar.gz"),
        "TMPDIR": str(tmp_path),
        "CURL_FAIL": "1",
    }
    result = subprocess.run(
        ["sh", str(installer), "--dir", str(binary_dir)],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0
    assert executable.read_bytes() == b"previous release"
    assert not list(binary_dir.glob(f".{app}.tmp.*"))
    assert not list(tmp_path.glob(f"install-{app}.*"))


@pytest.mark.parametrize("tool", TOOLS)
def test_default_target_dry_run_does_not_write_to_home(
    tmp_path: Path, tool: str
) -> None:
    app = f"fr-{tool}"
    installer = PACKAGE / tool / "scripts" / "install.sh"
    result = subprocess.run(
        ["sh", str(installer), "--dry-run"],
        env=os.environ,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert f"{os.environ['HOME']}/.local/bin/{app}" in result.stdout
