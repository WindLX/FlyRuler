"""dockur VM 源码快照、隔离目录及 OEM 启动契约。"""

import json
import subprocess
from unittest.mock import patch
from zipfile import ZipFile

import prepare_msvc_vm
import pytest
from windows_msvc import acceptance


def test_vm_snapshot_excludes_host_builds_and_preserves_source(tmp_path, monkeypatch):
    package = tmp_path / "package"
    files = {
        "python/fly_ruler_core/__init__.py": "# candidate\n",
        "python/fly_ruler_core/host.so": "host binary",
        "python/fly_ruler_core/host.pyd": "host binary",
        "python/fly_ruler_core/__pycache__/module.pyc": "cache",
        "rust/src/lib.rs": "// source\n",
        "rust/target/release/module.dll": "host binary",
        "rust/Cargo.toml": "[package]\n",
        "pyproject.toml": "[project]\n",
        "README.md": "package",
        "LICENSE": "license",
    }
    for name, content in files.items():
        path = package / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    monkeypatch.setattr(prepare_msvc_vm, "PACKAGE", package)
    output = tmp_path / "vm"
    installer = tmp_path / "official-installer.exe"
    installer.write_bytes(b"installer fixture")
    with patch(
        "prepare_msvc_vm.subprocess.run",
        side_effect=[
            subprocess.CompletedProcess([], 0, stdout="revision\n"),
            subprocess.CompletedProcess([], 0, stdout=" M python/file.py\n"),
        ],
    ):
        prepare_msvc_vm.prepare(
            output,
            image="dockurr/windows@sha256:example",
            binutils_installer=installer,
        )
    with ZipFile(output / "oem/source.zip") as archive:
        assert set(archive.namelist()) == {
            "python/fly_ruler_core/__init__.py",
            "rust/src/lib.rs",
            "rust/Cargo.toml",
            "pyproject.toml",
            "README.md",
            "LICENSE",
        }
        assert archive.read("python/fly_ruler_core/__init__.py") == b"# candidate\n"
    snapshot = json.loads((output / "oem/snapshot.json").read_text())
    assert (output / "oem/binutils-installer.exe").read_bytes() == b"installer fixture"
    assert snapshot["image"] == "dockurr/windows@sha256:example"
    compose = (output / "compose.yaml").read_text()
    assert "127.0.0.1:8006:8006" in compose
    assert "./oem:/oem:ro" in compose
    assert "./storage:/storage" in compose
    assert "./exchange:/shared" in compose
    assert list((output / "storage").iterdir()) == []
    with pytest.raises(FileExistsError):
        prepare_msvc_vm.prepare(output, image="unused")


def test_vm_reuses_msvc_install_and_acceptance_scripts():
    script = (prepare_msvc_vm.VALIDATION / "vm-bootstrap.ps1").read_text()
    for name in ("install.ps1", "entrypoint.cmd", "build.ps1", "acceptance.py"):
        assert name in script
    assert "vm-status.json" in script
    assert "Stop-Transcript" in script
    assert r"\\host.lan\Data" in script


def test_windows_setup_enables_python_long_artifact_paths():
    script = (prepare_msvc_vm.VALIDATION / "install.ps1").read_text()
    assert r"HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem" in script
    assert "-Name LongPathsEnabled -Value 1 -Type DWord" in script
    assert script.index("LongPathsEnabled") < script.index("-m pip")


def test_windows_producer_exits_before_cache_deletion_and_restore(tmp_path):
    events = []

    def produce(command, **kwargs):
        assert kwargs["check"] is True
        assert "--prepare-mode" in command
        events.append("producer-exited")
        return subprocess.CompletedProcess(command, 0)

    def restore(directory, mode):
        assert events[-1] == "producer-exited"
        assert mode in directory.name
        events.append("delete-and-restore")

    with (
        patch.object(
            acceptance.sys, "argv", ["acceptance.py", "--output", str(tmp_path)]
        ),
        patch.object(acceptance.sys, "platform", "win32"),
        patch.object(acceptance.subprocess, "run", side_effect=produce),
        patch.object(acceptance, "verify_relocated", side_effect=restore),
        patch.object(
            acceptance.fr,
            "Compiler",
            side_effect=AssertionError("Parent loaded a model"),
        ),
    ):
        acceptance.main()
    assert events == ["producer-exited", "delete-and-restore"] * 4
    report = json.loads((tmp_path / "report.json").read_text())
    assert report["status"] == "passed"
    assert len(report["cases"]) == 4
