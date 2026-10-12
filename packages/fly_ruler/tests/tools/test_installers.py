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


def _source_tree(
    root: Path,
    tool: str,
    *,
    layout: str = "tool",
    binary: bytes | None = b"local build",
) -> Path:
    """造一个最小工具源码树；binary 为 None 表示只有源码、还没构建。"""
    tool_dir = (
        root / tool if layout == "tool" else root / "packages" / "fly_ruler" / tool
    )
    tool_dir.mkdir(parents=True)
    (tool_dir / "justfile").write_text("build:\n\t@echo build\n", encoding="utf-8")
    (tool_dir / "version.json").write_text('{"version": "9.9.9"}\n', encoding="utf-8")
    if binary is not None:
        built = tool_dir / "bin"
        built.mkdir()
        (built / f"fr-{tool}").write_bytes(binary)
    return tool_dir


def _fake_just(directory: Path) -> None:
    """假 just：记录调用与工作目录，按 JUST_PAYLOAD 造出 bin/<JUST_APP>。"""
    just = directory / "just"
    just.write_text(
        "#!/usr/bin/env python3\n"
        "import os, pathlib, sys\n"
        "log = os.environ.get('JUST_LOG')\n"
        "if log:\n"
        "    with open(log, 'a', encoding='utf-8') as handle:\n"
        "        handle.write(' '.join(sys.argv[1:]) + ' @ ' + os.getcwd() + '\\n')\n"
        "if os.environ.get('JUST_FAIL') == '1':\n"
        "    raise SystemExit(1)\n"
        "target = pathlib.Path('bin') / os.environ['JUST_APP']\n"
        "target.parent.mkdir(parents=True, exist_ok=True)\n"
        "target.write_bytes(pathlib.Path(os.environ['JUST_PAYLOAD']).read_bytes())\n"
        "if os.environ['JUST_APP'] == 'fr-studio':\n"
        "    for alias in ('fr-plot', 'fr-graph'):\n"
        "        (pathlib.Path('bin') / alias).write_bytes("
        "pathlib.Path(os.environ['JUST_PAYLOAD']).read_bytes())\n",
        encoding="utf-8",
    )
    just.chmod(0o755)


def _source_env(tmp_path: Path, fake_bin: Path, app: str) -> dict[str, str]:
    payload = tmp_path / "payload.bin"
    payload.write_bytes(b"built by just")
    return os.environ | {
        "PATH": f"{fake_bin}{os.pathsep}{os.environ['PATH']}",
        "URL_LOG": str(tmp_path / "urls.txt"),
        "CURL_FAIL": "1",
        "FIXTURE_ARCHIVE": str(tmp_path / "missing.tar.gz"),
        "JUST_LOG": str(tmp_path / "just.txt"),
        "JUST_APP": app,
        "JUST_PAYLOAD": str(payload),
        "TMPDIR": str(tmp_path),
    }


def _run(
    installer: Path, env: dict[str, str], *args: str
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["sh", str(installer), *args],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize("tool", TOOLS)
@pytest.mark.parametrize("layout", ("tool", "package", "direct"))
def test_source_install_uses_prebuilt_binary_and_never_contacts_network(
    tmp_path: Path, tool: str, layout: str
) -> None:
    app = f"fr-{tool}"
    installer = PACKAGE / tool / "scripts" / "install.sh"
    fake_bin = tmp_path / "fake-bin"
    fake_bin.mkdir()
    _fake_curl(fake_bin)
    _fake_just(fake_bin)
    src = tmp_path / "repo"
    tool_dir = _source_tree(src, tool, layout="tool" if layout == "tool" else "package")
    target = tool_dir if layout == "direct" else src
    bin_dir = tmp_path / "bin"
    env = _source_env(tmp_path, fake_bin, app) | {"JUST_FAIL": "1"}

    installed = _run(
        installer, env, "--source", str(target), "--no-build", "--dir", str(bin_dir)
    )
    assert installed.returncode == 0, installed.stdout + installed.stderr
    executable = bin_dir / app
    assert executable.read_bytes() == b"local build"
    assert executable.stat().st_mode & 0o111
    assert "已从源码安装" in installed.stdout
    assert "9.9.9" in installed.stdout
    # 假 curl 与假 just 都注定失败：源码模式下它们不该被调用。
    assert not (tmp_path / "urls.txt").exists()
    assert not (tmp_path / "just.txt").exists()

    uninstalled = _run(installer, env, "--dir", str(bin_dir), "--uninstall")
    assert uninstalled.returncode == 0, uninstalled.stdout + uninstalled.stderr
    assert not executable.exists()


@pytest.mark.parametrize("tool", TOOLS)
def test_source_builds_in_place_when_binary_is_missing(
    tmp_path: Path, tool: str
) -> None:
    app = f"fr-{tool}"
    installer = PACKAGE / tool / "scripts" / "install.sh"
    fake_bin = tmp_path / "fake-bin"
    fake_bin.mkdir()
    _fake_just(fake_bin)
    src = tmp_path / "repo"
    tool_dir = _source_tree(src, tool, binary=None)
    bin_dir = tmp_path / "bin"
    env = _source_env(tmp_path, fake_bin, app)

    result = _run(installer, env, "--source", str(src), "--dir", str(bin_dir))
    assert result.returncode == 0, result.stdout + result.stderr
    assert "构建源码" in result.stdout
    assert (bin_dir / app).read_bytes() == b"built by just"
    calls = (tmp_path / "just.txt").read_text(encoding="utf-8")
    assert f"build @ {tool_dir}" in calls


@pytest.mark.parametrize("tool", TOOLS)
def test_source_no_build_fails_without_binary_and_keeps_previous(
    tmp_path: Path, tool: str
) -> None:
    app = f"fr-{tool}"
    installer = PACKAGE / tool / "scripts" / "install.sh"
    fake_bin = tmp_path / "fake-bin"
    fake_bin.mkdir()
    _fake_just(fake_bin)
    src = tmp_path / "repo"
    _source_tree(src, tool, binary=None)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    executable = bin_dir / app
    executable.write_bytes(b"previous local build")
    env = _source_env(tmp_path, fake_bin, app)

    result = _run(
        installer, env, "--source", str(src), "--no-build", "--dir", str(bin_dir)
    )
    assert result.returncode != 0
    assert "just build" in result.stderr
    assert executable.read_bytes() == b"previous local build"
    assert not (tmp_path / "just.txt").exists()
    assert not list(bin_dir.glob(f".{app}.tmp.*"))


@pytest.mark.parametrize("tool", TOOLS)
def test_source_argument_conflicts(tmp_path: Path, tool: str) -> None:
    app = f"fr-{tool}"
    installer = PACKAGE / tool / "scripts" / "install.sh"
    src = tmp_path / "repo"
    _source_tree(src, tool)
    empty = tmp_path / "empty"
    empty.mkdir()
    cases = (
        (("--version", "v1.0.0", "--source", str(src)), "不能同时使用"),
        (("--no-build",), "只能与 --source"),
        (("--source", str(empty)), "找不到"),
        (("--source", str(tmp_path / "missing")), "源码目录不存在"),
    )
    for args, needle in cases:
        result = _run(installer, os.environ, *args)
        assert result.returncode == 2, f"{args}: {result.stdout}{result.stderr}"
        assert needle in result.stderr, f"{args}: {result.stderr}"
    assert app  # 参数解析阶段就返回，没有写任何安装目录


@pytest.mark.parametrize("tool", TOOLS)
def test_source_dry_run_reports_source_without_building(
    tmp_path: Path, tool: str
) -> None:
    app = f"fr-{tool}"
    installer = PACKAGE / tool / "scripts" / "install.sh"
    fake_bin = tmp_path / "fake-bin"
    fake_bin.mkdir()
    _fake_just(fake_bin)
    src = tmp_path / "repo"
    tool_dir = _source_tree(src, tool, binary=None)
    bin_dir = tmp_path / "bin"
    env = _source_env(tmp_path, fake_bin, app)

    pending = _run(
        installer, env, "--source", str(src), "--dir", str(bin_dir), "--dry-run"
    )
    assert pending.returncode == 0, pending.stdout + pending.stderr
    assert "将从源码构建" in pending.stdout
    assert not (tmp_path / "just.txt").exists()
    assert not bin_dir.exists()

    (tool_dir / "bin").mkdir()
    (tool_dir / "bin" / app).write_bytes(b"local build")
    ready = _run(
        installer, env, "--source", str(src), "--dir", str(bin_dir), "--dry-run"
    )
    assert ready.returncode == 0, ready.stdout + ready.stderr
    assert "将从源码安装" in ready.stdout
    assert not (tmp_path / "just.txt").exists()
    assert not bin_dir.exists()


STUDIO = "studio"
STUDIO_COMMANDS = ("fr-studio", "fr-plot", "fr-graph")


def _studio_archive(path: Path, binaries: dict[str, bytes]) -> None:
    """统一资产：fr-studio/ 目录内一次携带三个命令与许可证。"""
    root = path.parent / "fr-studio"
    root.mkdir(exist_ok=True)
    for name, content in binaries.items():
        (root / name).write_bytes(content)
    (root / "LICENSE").write_text("project license\n", encoding="utf-8")
    with tarfile.open(path, "w:gz") as output:
        output.add(root, arcname="fr-studio")


def test_studio_install_writes_three_commands_and_uninstall_removes_them(
    tmp_path: Path,
) -> None:
    installer = PACKAGE / STUDIO / "scripts" / "install.sh"
    fake_bin = tmp_path / "fake-bin"
    fake_bin.mkdir()
    _fake_curl(fake_bin)
    archive = tmp_path / _asset_name("fr-studio")
    url_log = tmp_path / "urls.txt"
    _studio_archive(archive, {name: b"version one" for name in STUDIO_COMMANDS})
    prefix = tmp_path / "prefix"
    env = os.environ | {
        "PATH": f"{fake_bin}{os.pathsep}{os.environ['PATH']}",
        "URL_LOG": str(url_log),
        "FIXTURE_ARCHIVE": str(archive),
        "TMPDIR": str(tmp_path),
    }

    installed = subprocess.run(
        ["sh", str(installer), "--prefix", str(prefix)],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert installed.returncode == 0, installed.stdout + installed.stderr
    for name in STUDIO_COMMANDS:
        executable = prefix / "bin" / name
        assert executable.read_bytes() == b"version one"
        assert executable.stat().st_mode & 0o111
    assert "releases/latest/download/" + _asset_name("fr-studio") in url_log.read_text(
        encoding="utf-8"
    )

    _studio_archive(archive, {name: b"version two" for name in STUDIO_COMMANDS})
    upgraded = subprocess.run(
        ["sh", str(installer), "--version", "v2.3.4", "--prefix", str(prefix)],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert upgraded.returncode == 0, upgraded.stdout + upgraded.stderr
    for name in STUDIO_COMMANDS:
        assert (prefix / "bin" / name).read_bytes() == b"version two"
    assert "releases/download/v2.3.4/" + _asset_name("fr-studio") in url_log.read_text(
        encoding="utf-8"
    )

    (prefix / "simulation-data").mkdir()
    (prefix / "simulation-data" / "keep.txt").write_text("keep", encoding="utf-8")
    preview = subprocess.run(
        ["sh", str(installer), "--prefix", str(prefix), "--uninstall", "--dry-run"],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert preview.returncode == 0, preview.stdout + preview.stderr
    uninstalled = subprocess.run(
        ["sh", str(installer), "--prefix", str(prefix), "--uninstall"],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert uninstalled.returncode == 0, uninstalled.stdout + uninstalled.stderr
    for name in STUDIO_COMMANDS:
        assert not (prefix / "bin" / name).exists()
    assert (prefix / "simulation-data" / "keep.txt").is_file()


def test_studio_download_failure_keeps_commands_and_cleans_staging(
    tmp_path: Path,
) -> None:
    installer = PACKAGE / STUDIO / "scripts" / "install.sh"
    fake_bin = tmp_path / "fake-bin"
    fake_bin.mkdir()
    _fake_curl(fake_bin)
    binary_dir = tmp_path / "bin"
    binary_dir.mkdir()
    for name in STUDIO_COMMANDS:
        (binary_dir / name).write_bytes(b"previous release")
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
    for name in STUDIO_COMMANDS:
        assert (binary_dir / name).read_bytes() == b"previous release"
        assert not list(binary_dir.glob(f".{name}.tmp.*"))
    assert not list(tmp_path.glob("install-fr-studio.*"))


def test_studio_default_target_dry_run_lists_three_commands(tmp_path: Path) -> None:
    installer = PACKAGE / STUDIO / "scripts" / "install.sh"
    result = subprocess.run(
        ["sh", str(installer), "--dry-run"],
        env=os.environ,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    for name in STUDIO_COMMANDS:
        assert f"{os.environ['HOME']}/.local/bin/{name}" in result.stdout


@pytest.mark.parametrize("layout", ("tool", "package", "direct"))
def test_studio_source_install_uses_prebuilt_commands_without_network(
    tmp_path: Path, layout: str
) -> None:
    installer = PACKAGE / STUDIO / "scripts" / "install.sh"
    fake_bin = tmp_path / "fake-bin"
    fake_bin.mkdir()
    _fake_curl(fake_bin)
    _fake_just(fake_bin)
    src = tmp_path / "repo"
    tool_dir = _source_tree(
        src, STUDIO, layout="tool" if layout == "tool" else "package", binary=None
    )
    binary_dir = tool_dir / "bin"
    binary_dir.mkdir()
    for name in STUDIO_COMMANDS:
        (binary_dir / name).write_bytes(b"local build")
    target = tool_dir if layout == "direct" else src
    bin_dir = tmp_path / "bin"
    env = _source_env(tmp_path, fake_bin, "fr-studio") | {"JUST_FAIL": "1"}

    installed = _run(
        installer, env, "--source", str(target), "--no-build", "--dir", str(bin_dir)
    )
    assert installed.returncode == 0, installed.stdout + installed.stderr
    for name in STUDIO_COMMANDS:
        executable = bin_dir / name
        assert executable.read_bytes() == b"local build"
        assert executable.stat().st_mode & 0o111
    assert "已从源码安装" in installed.stdout
    assert "9.9.9" in installed.stdout
    assert not (tmp_path / "urls.txt").exists()
    assert not (tmp_path / "just.txt").exists()


def test_studio_source_builds_in_place_when_binary_is_missing(tmp_path: Path) -> None:
    installer = PACKAGE / STUDIO / "scripts" / "install.sh"
    fake_bin = tmp_path / "fake-bin"
    fake_bin.mkdir()
    _fake_just(fake_bin)
    src = tmp_path / "repo"
    tool_dir = _source_tree(src, STUDIO, binary=None)
    bin_dir = tmp_path / "bin"
    env = _source_env(tmp_path, fake_bin, "fr-studio")

    result = _run(installer, env, "--source", str(src), "--dir", str(bin_dir))
    assert result.returncode == 0, result.stdout + result.stderr
    assert "构建源码" in result.stdout
    for name in STUDIO_COMMANDS:
        assert (bin_dir / name).read_bytes() == b"built by just"
    calls = (tmp_path / "just.txt").read_text(encoding="utf-8")
    assert f"build @ {tool_dir}" in calls


def test_studio_source_no_build_fails_without_binary_and_keeps_previous(
    tmp_path: Path,
) -> None:
    installer = PACKAGE / STUDIO / "scripts" / "install.sh"
    fake_bin = tmp_path / "fake-bin"
    fake_bin.mkdir()
    _fake_just(fake_bin)
    src = tmp_path / "repo"
    _source_tree(src, STUDIO, binary=None)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name in STUDIO_COMMANDS:
        (bin_dir / name).write_bytes(b"previous local build")
    env = _source_env(tmp_path, fake_bin, "fr-studio")

    result = _run(
        installer, env, "--source", str(src), "--no-build", "--dir", str(bin_dir)
    )
    assert result.returncode != 0
    assert "just build" in result.stderr
    for name in STUDIO_COMMANDS:
        assert (bin_dir / name).read_bytes() == b"previous local build"
        assert not list(bin_dir.glob(f".{name}.tmp.*"))
    assert not (tmp_path / "just.txt").exists()


def test_studio_source_argument_conflicts_and_dry_run(tmp_path: Path) -> None:
    installer = PACKAGE / STUDIO / "scripts" / "install.sh"
    fake_bin = tmp_path / "fake-bin"
    fake_bin.mkdir()
    _fake_just(fake_bin)
    src = tmp_path / "repo"
    tool_dir = _source_tree(src, STUDIO, binary=None)
    empty = tmp_path / "empty"
    empty.mkdir()
    bin_dir = tmp_path / "bin"
    env = _source_env(tmp_path, fake_bin, "fr-studio")
    for args, needle in (
        (("--version", "v1.0.0", "--source", str(src)), "不能同时使用"),
        (("--no-build",), "只能与 --source"),
        (("--source", str(empty)), "找不到"),
        (("--source", str(tmp_path / "missing")), "源码目录不存在"),
    ):
        result = _run(installer, os.environ, *args)
        assert result.returncode == 2, f"{args}: {result.stdout}{result.stderr}"
        assert needle in result.stderr, f"{args}: {result.stderr}"

    pending = _run(
        installer, env, "--source", str(src), "--dir", str(bin_dir), "--dry-run"
    )
    assert pending.returncode == 0, pending.stdout + pending.stderr
    assert "将从源码构建" in pending.stdout
    assert not (tmp_path / "just.txt").exists()
    assert not bin_dir.exists()

    binary_dir = tool_dir / "bin"
    binary_dir.mkdir()
    for name in STUDIO_COMMANDS:
        (binary_dir / name).write_bytes(b"local build")
    ready = _run(
        installer, env, "--source", str(src), "--dir", str(bin_dir), "--dry-run"
    )
    assert ready.returncode == 0, ready.stdout + ready.stderr
    assert "将从源码安装" in ready.stdout
    assert not bin_dir.exists()
