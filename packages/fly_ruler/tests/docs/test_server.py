"""文档站点的真实 HTTP、多页路由、生命周期与命令行行为。"""

import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import time
from importlib.metadata import version
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

import pytest
import uvicorn
from fly_ruler_docs import serve, start
from fly_ruler_docs import server as implementation
from fly_ruler_docs.cli import _app
from typer.testing import CliRunner


@pytest.fixture
def site(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "fly_ruler_docs"
    static = root / "_static"
    (static / "guide" / "nested").mkdir(parents=True)
    (static / "assets").mkdir()
    for path, content in {
        "index.html": "<html>Docs home</html>",
        "guide/start.html": "<html>Quick start</html>",
        "guide/nested/index.html": "<html>Nested index</html>",
        "404.html": "<html>Page not found</html>",
        "assets/main.js": "console.log('docs');",
        "assets/main.css": "body { color: black; }",
    }.items():
        (static / path).write_text(content)
    monkeypatch.setattr(implementation, "files", lambda package: root)
    return root


def _read(url: str) -> bytes:
    with urlopen(url, timeout=5) as response:
        return response.read()


def test_real_http_pages_assets_and_close(site: Path) -> None:
    with start(open_browser=False) as server:
        assert _read(server.url + "/") == b"<html>Docs home</html>"
        for route in ("/guide/start", "/guide/start.html?source=docs"):
            assert _read(server.url + route) == b"<html>Quick start</html>"
        assert _read(server.url + "/guide/nested") == b"<html>Nested index</html>"
        assert _read(server.url + "/guide/nested/") == b"<html>Nested index</html>"
        assert _read(server.url + "/assets/main.js?v=1") == b"console.log('docs');"
        assert b"color: black" in _read(server.url + "/assets/main.css")
        address = server.url
    server.close()
    with pytest.raises(OSError):
        _read(address)


@pytest.mark.parametrize(
    "route",
    ["/absent", "/assets/missing.js", "/api/run", "/%2e%2e/private.html"],
)
def test_missing_and_traversal_are_not_homepage(site: Path, route: str) -> None:
    (site.parent / "private.html").write_text("private outside root")
    with start(open_browser=False) as server:
        with pytest.raises(HTTPError) as raised:
            _read(server.url + route)
        assert raised.value.code == 404
        assert b"Docs home" not in raised.value.read()


def test_start_from_other_working_directory(
    site: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    monkeypatch.chdir(site.parent)
    with start(open_browser=False, print_url=False) as server:
        assert b"Docs home" in _read(server.url)
    assert not capsys.readouterr().err


def test_port_conflict_does_not_open_browser(
    site: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    opened: list[str] = []
    monkeypatch.setattr(implementation.webbrowser, "open", opened.append)
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        with pytest.raises(OSError):
            start(port=listener.getsockname()[1])
    assert opened == []


def test_browser_opens_only_after_real_readiness(
    site: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pages: list[bytes] = []

    def open_page(url: str) -> bool:
        pages.append(_read(url))
        return True

    monkeypatch.setattr(implementation.webbrowser, "open", open_page)
    with start():
        assert pages == [b"<html>Docs home</html>"]


def test_browser_failure_keeps_readable_service(
    site: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr(implementation.webbrowser, "open", lambda url: False)
    with start() as server:
        assert b"Docs home" in _read(server.url)
        assert server.url in caplog.text


def test_missing_site_fails_before_opening_browser(
    site: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (site / "_static/index.html").unlink()
    opened: list[str] = []
    monkeypatch.setattr(implementation.webbrowser, "open", opened.append)
    with pytest.raises(FileNotFoundError, match="static site is missing"):
        start()
    assert opened == []


@pytest.mark.parametrize("port", [-1, 65536])
def test_invalid_port(site: Path, port: int) -> None:
    with pytest.raises(ValueError, match="between 0 and 65535"):
        start(port=port, open_browser=False)


def test_startup_exception_returns_to_owner_and_releases_port(
    site: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def fail(self: uvicorn.Server, sockets: list[socket.socket]) -> None:
        raise RuntimeError("startup failed")

    monkeypatch.setattr(uvicorn.Server, "serve", fail)
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    with pytest.raises(RuntimeError, match="Docs server failed") as raised:
        start(port=port, open_browser=False)
    assert isinstance(raised.value.__cause__, RuntimeError)
    assert str(raised.value.__cause__) == "startup failed"
    with socket.socket() as replacement:
        replacement.bind(("127.0.0.1", port))


def test_serve_interrupt_returns_without_exiting_host(
    site: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = implementation.threading.Thread.join

    def interrupt(
        thread: implementation.threading.Thread, timeout: float | None = None
    ) -> None:
        if timeout is not None:
            raise KeyboardInterrupt
        original(thread, timeout)

    monkeypatch.setattr(implementation.threading.Thread, "join", interrupt)
    serve(open_browser=False)


def test_version_and_help_need_no_static_site() -> None:
    runner = CliRunner()
    result = runner.invoke(_app, ["--version"])
    assert result.exit_code == 0
    assert version("fly-ruler") in result.stdout
    assert runner.invoke(_app, ["--help"]).exit_code == 0


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX process signal delivery")
@pytest.mark.parametrize("arguments", [[], ["serve"]])
@pytest.mark.parametrize("stop_signal", [signal.SIGINT, signal.SIGTERM])
def test_cli_live_service_and_signal_shutdown(
    site: Path, arguments: list[str], stop_signal: signal.Signals
) -> None:
    # 独立包副本含测试站点；不向真实源码目录注入假网页。
    source = Path(implementation.__file__).parent
    for name in ("__init__.py", "cli.py", "server.py"):
        shutil.copyfile(source / name, site / name)
    environment = os.environ.copy()
    environment["PYTHONPATH"] = str(site.parent)
    log_path = site.parent / "cli.log"
    with log_path.open("w") as log:
        process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "fly_ruler_docs.cli",
                *arguments,
                "--no-open",
            ],
            cwd=site.parent,
            env=environment,
            stdout=log,
            stderr=log,
        )
        try:
            deadline = time.monotonic() + 10
            address = None
            while time.monotonic() < deadline:
                text = log_path.read_text()
                found = re.search(r"Docs URL: (http://[^\s]+)", text)
                if found:
                    address = found.group(1)
                    break
                assert process.poll() is None, text
                time.sleep(0.02)
            assert address is not None, log_path.read_text()
            assert text.splitlines()[:2] == [
                "Starting Docs server...",
                f"Docs URL: {address}",
            ]
            assert b"Quick start" in _read(address + "/guide/start")
            process.send_signal(stop_signal)
            assert process.wait(timeout=10) == 0, log_path.read_text()
            with pytest.raises(OSError):
                _read(address)
        finally:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=5)


def test_import_does_not_load_core_std_or_require_assets() -> None:
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys; import fly_ruler_docs; "
            "assert not any(n.startswith(('fly_ruler_core', 'fly_ruler_std')) "
            "for n in sys.modules)",
        ],
        check=False,
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode == 0, result.stderr


def test_cli_reports_missing_site_and_invalid_port(site: Path) -> None:
    (site / "_static/index.html").unlink()
    runner = CliRunner()
    missing = runner.invoke(_app, ["serve", "--no-open", "--no-print-url"])
    assert missing.exit_code == 1
    assert "static site is missing" in missing.output
    assert runner.invoke(_app, ["serve", "--port", "-1"]).exit_code == 2


def test_early_server_exit_does_not_report_ready(
    site: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    async def stop(self: uvicorn.Server, sockets: list[socket.socket]) -> None:
        return

    opened: list[str] = []
    monkeypatch.setattr(uvicorn.Server, "serve", stop)
    monkeypatch.setattr(implementation.webbrowser, "open", opened.append)
    with pytest.raises(RuntimeError, match="before readiness"):
        start()
    assert opened == []
    assert capsys.readouterr().err.splitlines() == ["Starting Docs server..."]


def test_context_exception_still_closes_service(site: Path) -> None:
    with (
        pytest.raises(ValueError, match="caller error"),
        start(open_browser=False) as server,
    ):
        address = server.url
        raise ValueError("caller error")
    with pytest.raises(OSError):
        _read(address)
