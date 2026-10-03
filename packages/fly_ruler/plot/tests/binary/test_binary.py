"""Verify the compiled binary's TS, typed downloads and runtime independence."""

import json
import os
import re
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

    def test_offline_init_needs_no_deno_and_preserves_user_files(self):
        with tempfile.TemporaryDirectory() as directory, ExitStack() as servers:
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
            subprocess.run(["deno", "task", "check"], cwd=destination, check=True)
            tutorial = (
                PLOT.parents[2] / "docs/guide/components/plot-scripting.md"
            ).read_text(encoding="utf-8")
            examples = [
                code
                for code in re.findall(r"```ts\n(.*?)\n```", tutorial, re.S)
                if "const createView: PlotScript" in code
            ]
            self.assertEqual(len(examples), 2)
            for experiment in ["experiment-a", "experiment-b"]:
                data = root / "data" / experiment
                data.mkdir(parents=True)
                shutil.copyfile(
                    PLOT / "tests/server/test-data/test_data.parquet",
                    data / "run.parquet",
                )
            for index, code in enumerate(examples):
                path = destination / f"tutorial-{index}.ts"
                path.write_text(code, encoding="utf-8")
                base = servers.enter_context(
                    self.run_server(
                        root,
                        {**os.environ, "XDG_CACHE_HOME": str(root / "cache")},
                        path,
                    )
                )
                request = urllib.request.Request(
                    base + "/script/run",
                    data=json.dumps({"path": str(path)}).encode(),
                    headers={"Content-Type": "application/json"},
                )
                output = json.load(urllib.request.urlopen(request))
                self.assertEqual(output["exitCode"], 0, output["stderr"])
                self.assertEqual(len(output["result"]["view"]["charts"]), index + 1)
                self.assertEqual(
                    len(output["result"]["view"]["charts"][0]["curveStyles"]),
                    1 if index == 0 else 4,
                )
            script = destination / "comparison.ts"
            script.write_text("user script", encoding="utf-8")
            repeated = subprocess.run(
                [str(BINARY), "script", "init", str(destination)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(repeated.returncode, 0)
            self.assertIn("already exists", repeated.stderr)
            self.assertEqual(script.read_text(), "user script")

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
            base = servers.enter_context(self.run_server(root, environment, script))
            listing = json.load(urllib.request.urlopen(base + "/script/files"))
            self.assertEqual(listing["entry"], "comparison.ts")
            file = json.load(urllib.request.urlopen(base + "/script/file?id=helper.ts"))
            save = urllib.request.Request(
                base + "/script/file",
                method="PUT",
                data=json.dumps(
                    {
                        "id": file["id"],
                        "revision": file["revision"],
                        "content": file["content"],
                    }
                ).encode(),
                headers={"Content-Type": "application/json"},
            )
            self.assertEqual(
                json.load(urllib.request.urlopen(save))["content"], file["content"]
            )
            for asset in (PLOT / "dist/assets").glob("*worker*.js"):
                content = urllib.request.urlopen(
                    base.replace("/api", "") + "/assets/" + asset.name
                ).read()
                self.assertGreater(len(content), 1000)
            self.assertTrue(list((PLOT / "dist/assets").glob("ts.worker-*.js")))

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
