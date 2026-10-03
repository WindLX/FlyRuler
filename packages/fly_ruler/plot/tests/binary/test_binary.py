"""Verify the compiled binary's TS, typed downloads and runtime independence."""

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

PLOT = Path(__file__).resolve().parents[2]
BINARY = PLOT / "bin" / ("fr-plot.exe" if os.name == "nt" else "fr-plot")


class BinaryTests(unittest.TestCase):
    @contextmanager
    def run_server(self, root, environment, script=None):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        command = [
            str(BINARY),
            "serve",
            "--data-dir",
            str(root / "data"),
            "--port",
            str(port),
        ]
        if script:
            command += ["--script", str(script)]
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

    def test_compiled_types_script_and_fresh_helper(self):
        with tempfile.TemporaryDirectory() as directory, ExitStack() as servers:
            root = Path(directory)
            (root / "data").mkdir()
            shutil.copyfile(
                PLOT / "tests/server/test-data/test_data.parquet",
                root / "data/run.parquet",
            )
            environment = {**os.environ, "XDG_CACHE_HOME": str(root / "cache")}
            base = servers.enter_context(self.run_server(root, environment))
            (root / "plot-api.ts").write_bytes(
                urllib.request.urlopen(base + "/script/types").read()
            )
            script = root / "comparison.ts"
            script.write_bytes(urllib.request.urlopen(base + "/script/example").read())
            script.write_text(
                script.read_text().replace(
                    "name: `${source.name} [${batch}]`", "name: label"
                )
            )
            script.write_text(
                "import { label } from './helper.ts';\n" + script.read_text()
            )
            helper = root / "helper.ts"
            helper.write_text("export const label = 'First';")

            def execute():
                request = urllib.request.Request(
                    base + "/script/run",
                    data=json.dumps({"path": str(script)}).encode(),
                    headers={"Content-Type": "application/json"},
                )
                return json.load(urllib.request.urlopen(request))

            self.assertEqual(execute()["result"]["view"]["runs"][0]["name"], "First")
            helper.write_text("export const label = 'Second';")
            self.assertEqual(execute()["result"]["view"]["runs"][0]["name"], "Second")
            startup_base = servers.enter_context(
                self.run_server(root, environment, script)
            )
            self.assertEqual(
                json.load(urllib.request.urlopen(startup_base + "/script/startup"))[
                    "result"
                ]["view"]["runs"][0]["name"],
                "Second",
            )
            no_deno = servers.enter_context(
                self.run_server(
                    root, {**environment, "PATH": str(root / "empty-path")}, script
                )
            )
            failed = json.load(urllib.request.urlopen(no_deno + "/script/startup"))
            self.assertIn("External Deno", failed["error"])
            self.assertEqual(
                json.load(urllib.request.urlopen(no_deno + "/catalog"))[0]["id"],
                "run.parquet",
            )
            view = execute()["result"]["view"]
            request = urllib.request.Request(
                no_deno + "/export/python",
                data=json.dumps(
                    {
                        "view": view,
                        "outputDir": str(root / "export"),
                        "includeData": True,
                    }
                ).encode(),
                headers={"Content-Type": "application/json"},
            )
            self.assertEqual(json.load(urllib.request.urlopen(request))["warnings"], [])
            self.assertTrue((root / "export/plot.py").is_file())


if __name__ == "__main__":
    unittest.main()
