from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from scripts import build_tools


class NativeTargetTests(unittest.TestCase):
    def test_supported_native_targets(self) -> None:
        targets = (
            ("Linux", "x86_64", "x86_64-unknown-linux-gnu", "linux-x64", "so"),
            ("Linux", "aarch64", "aarch64-unknown-linux-gnu", "linux-arm64", "so"),
            ("Darwin", "x86_64", "x86_64-apple-darwin", "darwin-x64", "dylib"),
            ("Darwin", "arm64", "aarch64-apple-darwin", "darwin-arm64", "dylib"),
            ("Windows", "AMD64", "x86_64-pc-windows-msvc", "win32-x64", "dll"),
        )
        for (
            system,
            machine,
            expected_target,
            expected_binding,
            expected_extension,
        ) in targets:
            with (
                self.subTest(system=system, machine=machine),
                patch.object(build_tools.platform, "system", return_value=system),
                patch.object(build_tools.platform, "machine", return_value=machine),
            ):
                target, binding, extension, _ = build_tools.native_target()
                self.assertEqual(
                    (target, binding, extension),
                    (expected_target, expected_binding, expected_extension),
                )

    def test_unsupported_target_fails(self) -> None:
        with (
            patch.object(build_tools.platform, "system", return_value="Windows"),
            patch.object(build_tools.platform, "machine", return_value="ARM64"),
            self.assertRaises(build_tools.BuildError),
        ):
            build_tools.native_target()

    def test_windows_executable_suffix(self) -> None:
        with patch.object(build_tools.platform, "system", return_value="Windows"):
            self.assertEqual(build_tools.executable_name("graph"), "fr-graph.exe")


class DuckDbStagingTests(unittest.TestCase):
    def test_only_selected_binding_is_copied_and_license_is_kept(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = root / "source"
            staging = root / "staging"
            lockfile = source / "pnpm-lock.yaml"
            lockfile.parent.mkdir(parents=True)
            lockfile.write_text(
                "importers:\n\n  .:\n    dependencies:\n"
                "      '@duckdb/node-api':\n        specifier: 1.0.0\n"
                "        version: 1.0.0\n      zod:\n"
                "        specifier: 1.0.0\n        version: 1.0.0\n",
                encoding="utf-8",
            )
            modules = source / "node_modules" / "@duckdb"
            api = modules / "node-api"
            api.mkdir(parents=True)
            (api / "package.json").write_text(
                json.dumps(
                    {
                        "name": "@duckdb/node-api",
                        "version": "1.0.0",
                        "dependencies": {"@duckdb/node-bindings": "1.0.0"},
                    }
                ),
                encoding="utf-8",
            )
            bindings = modules / "node-bindings"
            bindings.mkdir()
            (bindings / "package.json").write_text(
                json.dumps(
                    {
                        "name": "@duckdb/node-bindings",
                        "version": "1.0.0",
                        "optionalDependencies": {
                            "@duckdb/node-bindings-linux-x64": "1.0.0",
                            "@duckdb/node-bindings-darwin-arm64": "1.0.0",
                        },
                    }
                ),
                encoding="utf-8",
            )
            for platform_name in ("linux-x64", "darwin-arm64"):
                native = modules / f"node-bindings-{platform_name}"
                native.mkdir()
                (native / "package.json").write_text(
                    json.dumps(
                        {
                            "name": f"@duckdb/node-bindings-{platform_name}",
                            "version": "1.0.0",
                        }
                    ),
                    encoding="utf-8",
                )
                (native / "duckdb.node").write_bytes(b"binding")
                (native / "libduckdb.so").write_bytes(b"library")
                (native / "LICENSE").write_text("MIT", encoding="utf-8")
                (native / "README.md").write_text("docs", encoding="utf-8")
                (native / "NOTICE.md").write_text("notice", encoding="utf-8")
                (native / "COPYRIGHT.md").write_text("copyright", encoding="utf-8")
                (native / "THIRD_PARTY_NOTICES.md").write_text(
                    "third party", encoding="utf-8"
                )
                (native / "tests").mkdir()
                (native / "tests" / "fixture.js").write_text("test", encoding="utf-8")
            zod = source / "node_modules" / "zod"
            zod.mkdir()
            (zod / "package.json").write_text(
                json.dumps({"name": "zod", "version": "1.0.0"}),
                encoding="utf-8",
            )

            artifacts = build_tools.copy_plot_runtime_dependencies(
                source, staging, "linux-x64", "so"
            )

            self.assertEqual(len(artifacts), 2)
            binding_directory = artifacts[0].parent
            self.assertTrue((binding_directory / "LICENSE").is_file())
            self.assertTrue((binding_directory / "NOTICE.md").is_file())
            self.assertTrue((binding_directory / "COPYRIGHT.md").is_file())
            self.assertTrue((binding_directory / "THIRD_PARTY_NOTICES.md").is_file())
            self.assertFalse((binding_directory / "README.md").exists())
            self.assertFalse((binding_directory / "tests").exists())
            self.assertEqual(len(list(staging.rglob("duckdb.node"))), 1)
            self.assertEqual(len(list(staging.rglob("libduckdb.so"))), 1)
            self.assertEqual(len(list(staging.rglob("node-bindings-darwin-arm64"))), 0)


class NativeDependencyTests(unittest.TestCase):
    def test_linux_missing_dependency_fails(self) -> None:
        with (
            patch.object(build_tools.platform, "system", return_value="Linux"),
            patch.object(
                build_tools.subprocess,
                "run",
                return_value=SimpleNamespace(stdout="libmissing.so => not found\n"),
            ) as run,
            self.assertRaises(build_tools.BuildError),
        ):
            build_tools.check_native_dependencies(Path("fr-graph"))
        self.assertEqual(run.call_args.args[0][0], "ldd")

    def test_macos_loader_path_dependency_resolves_from_package(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            library = Path(temporary_directory) / "libduckdb.dylib"
            executable = Path(temporary_directory) / "duckdb.node"
            library.touch()
            with (
                patch.object(build_tools.platform, "system", return_value="Darwin"),
                patch.object(
                    build_tools.subprocess,
                    "run",
                    return_value=SimpleNamespace(
                        stdout=(
                            f"{executable}:\n"
                            "\t@loader_path/libduckdb.dylib (compatibility version 1.0.0)\n"
                            "\t/usr/lib/libSystem.B.dylib (compatibility version 1.0.0)\n"
                        )
                    ),
                ) as run,
            ):
                build_tools.check_native_dependencies(executable)
            self.assertEqual(run.call_args.args[0][:2], ["otool", "-L"])

    def test_windows_dll_resolves_beside_native_module(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            module = Path(temporary_directory) / "duckdb.node"
            (Path(temporary_directory) / "duckdb.dll").touch()
            with (
                patch.object(build_tools.platform, "system", return_value="Windows"),
                patch.object(
                    build_tools.subprocess,
                    "run",
                    return_value=SimpleNamespace(
                        stdout="Image has the following dependencies:\n  duckdb.dll\n"
                    ),
                ) as run,
            ):
                build_tools.check_native_dependencies(module)
            self.assertEqual(run.call_args.args[0][:2], ["dumpbin", "/DEPENDENTS"])


if __name__ == "__main__":
    unittest.main()


class CommandLaunchTests(unittest.TestCase):
    def test_windows_pnpm_batch_is_launched_through_shell(self) -> None:
        with (
            patch.object(build_tools.shutil, "which", return_value="pnpm.cmd"),
            patch.object(build_tools.os, "name", "nt"),
            patch.object(build_tools.subprocess, "run") as launch,
        ):
            build_tools.run(["pnpm", "build"], cwd=Path("."))
        self.assertTrue(launch.call_args.kwargs["shell"])
        self.assertEqual(launch.call_args.args[0], ["pnpm.cmd", "build"])

    def test_missing_build_command_fails_explicitly(self) -> None:
        with (
            patch.object(build_tools.shutil, "which", return_value=None),
            self.assertRaises(build_tools.BuildError),
        ):
            build_tools.run(["pnpm", "build"], cwd=Path("."))
