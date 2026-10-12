"""统一 Studio 二进制回归：资源登记、工作区、模型与离线类型导出。"""

import hashlib
import json
import os
import shutil
import socket
import subprocess
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from contextlib import ExitStack, contextmanager
from pathlib import Path

STUDIO = Path(__file__).resolve().parents[2]
BINARY = STUDIO / "bin" / ("fr-studio.exe" if os.name == "nt" else "fr-studio")


def _request(base, path, payload=None, method=None):
    data = None if payload is None else json.dumps(payload).encode()
    request = urllib.request.Request(
        base + path,
        data=data,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    return json.load(urllib.request.urlopen(request))


def _status(base, path, payload=None, method=None):
    """Return the HTTP status, capturing the documented 4xx error contract."""
    data = None if payload is None else json.dumps(payload).encode()
    request = urllib.request.Request(
        base + path,
        data=data,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request) as response:
            return response.status
    except urllib.error.HTTPError as error:
        return error.code


class BinaryTests(unittest.TestCase):
    @contextmanager
    def run_server(self, root, environment):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        command = [str(BINARY), "serve", "--port", str(port)]
        with tempfile.TemporaryFile() as log:
            process = subprocess.Popen(command, env=environment, stdout=log, stderr=log)
            try:
                base = f"http://127.0.0.1:{port}/api"
                for _ in range(150):
                    if process.poll() is not None:
                        log.seek(0)
                        self.fail(log.read().decode())
                    try:
                        urllib.request.urlopen(base + "/health", timeout=1).close()
                        break
                    except (urllib.error.URLError, TimeoutError):
                        time.sleep(0.1)
                else:
                    self.fail("binary did not start")
                yield base
            finally:
                if process.poll() is None:
                    process.terminate()
                    process.wait(timeout=10)

    def test_bare_serve_registers_resources_without_scanning_cwd(self):
        with tempfile.TemporaryDirectory() as directory, ExitStack() as servers:
            root = Path(directory)
            data = root / "data"
            data.mkdir()
            (data / "run.parquet").write_bytes(
                (STUDIO / "tests/server/test-data/test_data.parquet").read_bytes()
            )
            environment = {**os.environ, "XDG_CACHE_HOME": str(root / "cache")}
            base = servers.enter_context(self.run_server(root, environment))

            # 编译程序的真实 HTTP 前端来自嵌入的 dist，而非源码服务。
            with urllib.request.urlopen(base.removesuffix("/api") + "/") as response:
                html = response.read().decode()
                self.assertIn("FlyRuler Studio", html)
                self.assertIn("text/html", response.headers["Content-Type"])

            # 裸启动是空白工作区：没有自动发现当前目录或数据目录。
            workspace = _request(base, "/workspace")
            self.assertIn("workspace", workspace)
            self.assertEqual(workspace["warnings"], [])
            self.assertEqual(_request(base, "/catalog"), [])

            registered = _request(base, "/resources", {"paths": [str(data)]})
            self.assertIn("roots", registered)
            data_resources = [
                item for item in registered["resources"] if item["kind"] == "data"
            ]
            self.assertEqual(len(data_resources), 1)
            catalog = _request(base, "/catalog")
            # id 是稳定的不透明资源 id，路径改用 relativePath 表达。
            self.assertEqual(catalog[0]["relativePath"], "run.parquet")
            self.assertTrue(catalog[0]["id"])
            self.assertEqual(catalog[0]["id"], data_resources[0]["id"])

            model_dir = root / "model"
            model_dir.mkdir()
            ir = (STUDIO.parent / "graph/test_data/test_system.json").read_bytes()
            checksum = hashlib.sha256(ir).hexdigest()
            (model_dir / "system.json").write_bytes(ir)
            (model_dir / "manifest.json").write_text(
                json.dumps(
                    {
                        "schema_version": 5,
                        "kind": "system",
                        "key": "binary-model",
                        "dependencies": {},
                        "files": {
                            "system_ir": {
                                "path": "system.json",
                                "checksum": checksum,
                                "size": len(ir),
                            }
                        },
                    }
                ),
                encoding="utf-8",
            )
            models = _request(base, "/resources", {"paths": [str(model_dir)]})
            model = next(
                item for item in models["resources"] if item["kind"] == "model"
            )
            snapshot = _request(base, f"/models/{model['id']}")
            self.assertEqual(snapshot["identity"], f"binary-model:{checksum}")
            self.assertEqual(snapshot["system"]["name"], json.loads(ir)["name"])

            # 未知资源与未知脚本按错误契约返回 404，脚本不因缺少入口而崩溃。
            self.assertEqual(_status(base, "/models/does-not-exist"), 404)
            self.assertEqual(
                _status(
                    base,
                    "/script/run",
                    {"scriptId": "missing", "timeoutMs": 1000},
                    method="POST",
                ),
                404,
            )

    def test_workspace_round_trip_and_export_without_external_deno(self):
        with tempfile.TemporaryDirectory() as directory, ExitStack() as servers:
            root = Path(directory)
            (root / "data").mkdir()
            environment = {**os.environ, "XDG_CACHE_HOME": str(root / "cache")}
            base = servers.enter_context(self.run_server(root, environment))

            workspace = {
                "version": 1,
                "roots": [],
                "resources": [],
                "documents": [],
                "layout": None,
                "activeDocumentId": None,
            }
            _request(base, "/workspace", workspace, method="PUT")
            loaded = _request(base, "/workspace")
            self.assertEqual(loaded["workspace"]["version"], 1)
            self.assertEqual(loaded["workspace"]["resources"], [])
            self.assertEqual(loaded["workspace"]["documents"], [])

            # 缺少外部 Deno 时，类型下载与 Python 导出仍然可用。
            no_deno = servers.enter_context(
                self.run_server(root, {**environment, "PATH": str(root / "empty-path")})
            )
            types = urllib.request.urlopen(no_deno + "/script/types").read().decode()
            self.assertIn("PlotScript", types)
            view = {
                "version": 1,
                "runs": [],
                "charts": [],
                "syncCharts": True,
                "maxPoints": 1600,
                "missing": "warn",
            }
            result = _request(
                no_deno,
                "/export/python",
                {"view": view, "outputDir": str(root / "export"), "includeData": False},
            )
            self.assertEqual(result["warnings"], [])
            self.assertTrue((root / "export/plot.py").is_file())

    def test_script_init_is_offline_and_preserves_user_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            destination = root / "analysis"
            result = subprocess.run(
                [str(BINARY), "script", "init", str(destination)],
                env={**os.environ, "PATH": str(root / "no-deno")},
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertIn("Script workspace initialized", result.stdout)
            self.assertIn("PlotScript", (destination / "plot-api.ts").read_text())
            self.assertIn(
                "'./plot-api.ts'", (destination / "comparison.ts").read_text()
            )
            (destination / "comparison.ts").write_text("user script", encoding="utf-8")
            repeated = subprocess.run(
                [str(BINARY), "script", "init", str(destination)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(repeated.returncode, 0)
            self.assertIn("already exists", repeated.stderr)
            self.assertEqual((destination / "comparison.ts").read_text(), "user script")

    @unittest.skipUnless(shutil.which("deno"), "external Deno is required")
    def test_file_script_root_registers_declared_modules_only(self):
        with tempfile.TemporaryDirectory() as directory, ExitStack() as servers:
            root = Path(directory)
            scripts = root / "scripts"
            scripts.mkdir()
            (scripts / "plot-api.ts").write_bytes(
                (STUDIO / "src/types/index.ts").read_bytes()
            )
            (scripts / "helper.ts").write_text(
                "export const maxPoints = 1200;\n", encoding="utf-8"
            )
            (scripts / "entry.ts").write_text(
                "import type { PlotScript } from './plot-api.ts';\n"
                "import { maxPoints } from './helper.ts';\n"
                "const createView: PlotScript = () => ({\n"
                "  version: 1,\n"
                "  runs: [],\n"
                "  charts: [],\n"
                "  syncCharts: true,\n"
                "  maxPoints,\n"
                "  missing: 'warn',\n"
                "});\n"
                "export default createView;\n",
                encoding="utf-8",
            )
            # 未声明的同目录兄弟文件；入口没有导入它，运行不应依赖它。
            (scripts / "unrelated.ts").write_text(
                "throw new Error('unrelated sibling must not be imported');\n",
                encoding="utf-8",
            )
            environment = {**os.environ, "XDG_CACHE_HOME": str(root / "cache")}
            base = servers.enter_context(self.run_server(root, environment))

            # 文件根登记入口及其声明的模块图（含类型声明文件），不扫描同目录的其它文件。
            registered = _request(
                base, "/resources", {"paths": [str(scripts / "entry.ts")]}
            )
            registered_scripts = [
                item for item in registered["resources"] if item["kind"] == "script"
            ]
            by_relative_path = {
                item["relativePath"]: item for item in registered_scripts
            }
            self.assertEqual(
                set(by_relative_path), {"entry.ts", "helper.ts", "plot-api.ts"}
            )
            self.assertNotIn("unrelated.ts", by_relative_path)
            entry_id = by_relative_path["entry.ts"]["id"]

            listing = _request(base, f"/script/files?scriptId={entry_id}")
            self.assertEqual(listing["entry"], entry_id)
            self.assertEqual(len(listing["files"]), 3)
            self.assertEqual(
                sorted(listing["files"]),
                sorted(item["id"] for item in registered_scripts),
            )

            output = _request(
                base,
                "/script/run",
                {"scriptId": entry_id, "timeoutMs": 30000},
                method="POST",
            )
            self.assertEqual(output.get("exitCode"), 0, output.get("stderr"))
            # helper 被真实加载：maxPoints 取自 helper 导出的 1200。
            self.assertEqual(output["result"]["view"]["maxPoints"], 1200)


if __name__ == "__main__":
    unittest.main()
