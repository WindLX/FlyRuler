"""Graph 的真实模型、HTTP、服务生命周期和 CLI 回归。"""

import asyncio
import json
import signal
import socket
import subprocess
import sys
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

import pytest
from fly_ruler_core import OperationContext, artifacts, runtime, targets
from fly_ruler_core import api as fr
from fly_ruler_core import compiler as compilation
from fly_ruler_std.runtime import graph
from fly_ruler_std.runtime.graph.cli import app
from typer.testing import CliRunner


@fr.block
def Plant() -> None:
    command = fr.input("command", (1,))
    value = fr.state("value", (1,))
    fr.dynamics({value: command})
    fr.output("value_out", value)


@fr.system
def System() -> None:
    command = fr.input("command", (1,))
    plant = Plant("plant")
    command >> plant.command
    fr.export(value=plant.value_out)


@pytest.fixture
def model():
    model_program = compilation.prepare(System.build("Root"))
    model_target = compilation.compile(model_program, target=targets.numpy)
    return runtime.bind(model_target)


def artifact(root: Path, name: str = "Root") -> Path:
    target = compilation.compile(
        compilation.prepare(System.build(name)), target=targets.numpy
    )
    return artifacts.save(target, output_dir=root)


def response(url: str) -> bytes:
    with urlopen(url, timeout=5) as result:
        return result.read()


def test_memory_snapshot_and_http(model) -> None:
    with graph.start(model, open_browser=False) as server:
        assert json.loads(response(server.url + "/api/health")) == {"status": "ok"}
        assert json.loads(response(server.url + "/api/system"))["name"] == "Root"
        assert b"<html" in response(server.url).lower()
        index = response(server.url).decode()
        import re

        js = re.search(r'src="([^"]+\.js)"', index)
        assert js is not None
        assert response(server.url + js.group(1))
        for path in ("/api/missing", "/assets/missing.js", "/%2e%2e/pyproject.toml"):
            with pytest.raises(HTTPError) as error:
                response(server.url + path)
            assert error.value.code == 404
    server.close()
    with pytest.raises(OSError):
        response(server.url + "/api/health")


def test_program_snapshot_needs_no_target_compilation() -> None:
    program = compilation.prepare(System.build("ProgramOnly"))
    with graph.start(program, open_browser=False) as server:
        assert json.loads(response(server.url + "/api/system"))["name"] == "ProgramOnly"


def test_source_project_snapshot_and_http(model, tmp_path: Path) -> None:
    import fly_ruler_core.projects as projects

    exported = projects.export(
        model.program, target=targets.CppTarget(), output_dir=tmp_path / "project"
    )
    saved = artifacts.save(exported, output_dir=tmp_path / "saved")
    restored = artifacts.read_project(saved)
    for source in (restored, saved):
        with graph.start(source, open_browser=False) as server:
            topology = json.loads(response(server.url + "/api/system"))
            assert topology == dict(model.program.system_ir)


def test_running_graph_keeps_its_verified_topology_snapshot(tmp_path: Path) -> None:
    path = artifact(tmp_path / "bundle")
    assert artifacts.open(path).topology()["name"] == "Root"
    with graph.start(path, open_browser=False) as server:
        assert json.loads(response(server.url + "/api/system"))["name"] == "Root"
        artifacts.open(path).file("system_ir").write_text("changed after startup")
        assert json.loads(response(server.url + "/api/system"))["name"] == "Root"
    with pytest.raises(ValueError, match="checksum"):
        artifacts.open(path).topology()


def test_disk_graph_loads_no_backend_after_core_entry(tmp_path: Path) -> None:
    path = artifact(tmp_path / "program")
    source = """
import importlib.abc
import json
import sys
import fly_ruler_core

class BlockEngines(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path, target=None):
        if (fullname.split('.')[0] in {'numpy', 'casadi'}
                or fullname == 'fly_ruler_core._core'):
            raise ModuleNotFoundError(f'Numerical engine blocked: {fullname}')
        return None

sys.meta_path.insert(0, BlockEngines())
from fly_ruler_std.runtime.graph.source import _snapshot
assert json.loads(_snapshot(ARTIFACT))['name'] == 'Root'
assert not {'casadi', 'jax', 'fly_ruler_core.runtime.providers'} & sys.modules.keys()
""".replace("ARTIFACT", repr(str(path)))
    result = subprocess.run(
        [sys.executable, "-c", source], capture_output=True, text=True, timeout=10
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_read_saved_model_and_cache(model, tmp_path: Path) -> None:
    saved = artifacts.save(model.target_program, output_dir=tmp_path / "saved")
    assert artifacts.open(saved).topology()["name"] == "Root"
    cached_program = compilation.prepare(
        System.build("Cached"),
        context=OperationContext(store=tmp_path / "cache"),
    )
    cached_target = compilation.compile(
        cached_program,
        target=targets.numpy,
        context=OperationContext(store=tmp_path / "cache"),
    )
    cached = runtime.bind(cached_target)
    assert cached.artifact is not None
    assert artifacts.open(cached.artifact.path).topology()["name"] == "Cached"
    with graph.start(tmp_path / "cache", open_browser=False) as server:
        assert json.loads(response(server.url + "/api/system"))["name"] == "Cached"


def test_explicit_artifact_does_not_follow_latest_cache(tmp_path: Path) -> None:
    import os

    from fly_ruler_std.runtime.graph.source import _snapshot

    earlier = artifact(tmp_path / "first", "First")
    latest = artifact(tmp_path / "second", "Latest")
    # 新目录即使带有现行版本号，也可能不是 core 支持的清单。
    unknown = tmp_path / "foreign"
    unknown.mkdir()
    index = json.loads((latest / "manifest.json").read_bytes())
    (unknown / "manifest.json").write_text(json.dumps(index | {"kind": "other"}))
    artifacts.open(latest).file("backend_source").unlink()
    os.utime(earlier / "manifest.json", ns=(1, 1))
    os.utime(latest / "manifest.json", ns=(2, 2))
    assert json.loads(_snapshot(earlier))["name"] == "First"
    with graph.start(tmp_path, open_browser=False) as server:
        assert json.loads(response(server.url + "/api/system"))["name"] == "Latest"
    artifacts.open(latest).file("system_ir").unlink()
    with pytest.raises(FileNotFoundError):
        _snapshot(tmp_path)


def test_ports_multiple_servers_and_context_exception(model) -> None:
    with graph.start(model, open_browser=False) as first:
        with graph.start(model, open_browser=False) as second:
            assert first.url != second.url
        port = int(first.url.rsplit(":", 1)[1])
        with pytest.raises(OSError):
            graph.start(model, port=port, open_browser=False)
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", port))
    with (
        pytest.raises(ValueError, match="caller"),
        graph.start(model, open_browser=False) as third,
    ):
        raise ValueError("caller")
    third.close()


def test_existing_event_loop(model) -> None:
    async def notebook() -> None:
        with graph.start(model, open_browser=False) as server:
            assert json.loads(response(server.url + "/api/health"))["status"] == "ok"

    asyncio.run(notebook())


def test_browser_failure_keeps_service(model, monkeypatch, caplog) -> None:
    monkeypatch.setattr("webbrowser.open", lambda url: False)
    with graph.start(model) as server:
        assert response(server.url + "/api/health")
        assert server.url in caplog.text


def test_invalid_artifact_and_dependency_cycle(tmp_path: Path) -> None:
    path = artifact(tmp_path / "bundle")
    manifest = path / "manifest.json"
    raw = json.loads(manifest.read_text())
    raw["kind"] = "target-program"
    raw["dependencies"] = {"self": "manifest.json"}
    manifest.write_text(json.dumps(raw))
    with pytest.raises(ValueError, match="cycle"):
        artifacts.open(path).topology()
    raw["schema_version"] = 0
    manifest.write_text(json.dumps(raw))
    with pytest.raises(ValueError, match="schema/layout"):
        graph.start(path, open_browser=False)
    with pytest.raises(FileNotFoundError):
        graph.start(tmp_path / "missing", open_browser=False)


def test_cli_help_and_error(tmp_path: Path) -> None:
    runner = CliRunner()
    for args in (["--help"], ["serve", "--help"]):
        result = runner.invoke(app, args)
        assert result.exit_code == 0, result.output
        assert "artifact" in result.output
    result = runner.invoke(
        app, ["serve", "--artifact", str(tmp_path / "missing"), "--no-open-browser"]
    )
    assert result.exit_code == 1
    assert "Graph:" in result.output


@pytest.mark.skipif(sys.platform == "win32", reason="requires POSIX process signals")
@pytest.mark.parametrize("shutdown_signal", [signal.SIGINT, signal.SIGTERM])
def test_cli_signal_stops_without_traceback(
    tmp_path: Path, shutdown_signal: signal.Signals
) -> None:
    import time

    path = artifact(tmp_path / "bundle")
    command = [
        sys.executable,
        "-c",
        "from fly_ruler_std.runtime.graph.cli import app; app()",
        "serve",
        "--artifact",
        str(path),
        "--port",
        "0",
        "--no-open-browser",
    ]
    log_path = tmp_path / "cli.log"
    with log_path.open("w") as log:
        process = subprocess.Popen(command, stdout=log, stderr=log, text=True)
    try:
        # 默认输出应先报告启动，再给出能提供响应的实际地址。
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            lines = log_path.read_text().splitlines()
            if len(lines) >= 2 and lines[1].startswith("Graph URL: "):
                break
            assert process.poll() is None, lines
            time.sleep(0.02)
        else:
            pytest.fail(log_path.read_text() or "CLI did not become ready")
        assert lines[0] == "Starting Graph server..."
        assert response(lines[1].removeprefix("Graph URL: ") + "/api/health")
        process.send_signal(shutdown_signal)
        assert process.wait(timeout=10) == 0, log_path.read_text()
        assert "Traceback" not in log_path.read_text()
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()


def test_fixed_port_can_be_restarted_after_requests(model) -> None:
    with graph.start(model, open_browser=False) as server:
        assert response(server.url + "/api/health")
        port = int(server.url.rsplit(":", 1)[1])
    with graph.start(model, port=port, open_browser=False) as restarted:
        assert response(restarted.url + "/api/health")


def test_startup_error_reaches_caller(model, monkeypatch) -> None:
    import uvicorn

    async def failed_start(self, sockets=None):
        raise RuntimeError("startup test failure")

    monkeypatch.setattr(uvicorn.Server, "serve", failed_start)
    with pytest.raises(RuntimeError, match="Graph server failed") as error:
        graph.start(model, open_browser=False)
    assert isinstance(error.value.__cause__, RuntimeError)


def test_python_snapshot_does_not_keep_model_alive() -> None:
    import gc
    import weakref

    model_program = compilation.prepare(System.build("Root"))
    model_target = compilation.compile(model_program, target=targets.numpy)
    model = runtime.bind(model_target)
    reference = weakref.ref(model)
    with graph.start(model, open_browser=False) as server:
        del model
        gc.collect()
        assert reference() is None
        assert json.loads(response(server.url + "/api/system"))["name"] == "Root"


@pytest.mark.skipif(sys.platform == "win32", reason="requires POSIX process signals")
def test_library_serve_releases_listener_before_returning(tmp_path: Path) -> None:
    """Ctrl+C中断阻塞调用后，调用进程必须能立即复用监听端口。"""
    source = artifact(tmp_path / "bundle")
    program = """
import os
import signal
import socket
import threading
from unittest.mock import patch
from fly_ruler_std.runtime import graph

server = graph.start(SOURCE, open_browser=False)
port = int(server.url.rsplit(":", 1)[1])
with patch("fly_ruler_std.runtime.graph.server.start", return_value=server):
    threading.Timer(0.05, lambda: os.kill(os.getpid(), signal.SIGINT)).start()
    graph.serve(SOURCE, open_browser=False)
with socket.socket() as listener:
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("127.0.0.1", port))
assert not any(thread.name == "fly-ruler-graph" for thread in threading.enumerate())
""".replace("SOURCE", repr(str(source)))
    result = subprocess.run(
        [sys.executable, "-c", program], capture_output=True, text=True, timeout=10
    )
    assert result.returncode == 0, result.stdout + result.stderr
