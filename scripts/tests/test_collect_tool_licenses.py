from __future__ import annotations

import base64
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import collect_tool_licenses as collector


def create_package(
    directory: Path,
    name: str,
    version: str,
    license_name: str,
    dependencies: dict[str, str] | None = None,
    optional_dependencies: dict[str, str] | None = None,
) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    manifest = {
        "name": name,
        "version": version,
        "license": license_name,
        "dependencies": dependencies or {},
        "optionalDependencies": optional_dependencies or {},
    }
    (directory / "package.json").write_text(json.dumps(manifest), encoding="utf-8")


class PackageClosureTests(unittest.TestCase):
    def test_collects_only_production_closure_and_preserves_legal_notices(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory) / "graph"
            create_package(
                root,
                "graph-root",
                "1.0.0",
                "UNLICENSED",
                optional_dependencies={"missing-native": "1.0.0"},
            )
            direct = Path(temporary_directory) / "direct"
            create_package(direct, "direct", "1.0.0", "MIT", {"nested": "1.0.0"})
            (direct / "LICENSE").write_text("direct license", encoding="utf-8")
            (direct / "NOTICE.md").write_text("notice", encoding="utf-8")
            (direct / "COPYRIGHT.md").write_text("copyright", encoding="utf-8")
            (direct / "THIRD_PARTY_NOTICES.md").write_text(
                "third party", encoding="utf-8"
            )
            nested_node_modules = direct / "node_modules" / "nested-copy"
            nested_node_modules.mkdir(parents=True)
            (nested_node_modules / "LICENSE").write_text("exclude", encoding="utf-8")
            nested = Path(temporary_directory) / "nested"
            create_package(nested, "nested", "1.0.0", "BSD-3-Clause")
            (nested / "LICENSE.txt").write_text("nested license", encoding="utf-8")
            tree = [
                {
                    "name": "graph-root",
                    "dependencies": {
                        "direct": {
                            "name": "direct",
                            "version": "1.0.0",
                            "path": str(direct),
                            "resolved": "https://registry.example/direct.tgz",
                            "dependencies": {
                                "nested": {
                                    "name": "nested",
                                    "version": "1.0.0",
                                    "path": str(nested),
                                    "resolved": "https://registry.example/nested.tgz",
                                }
                            },
                        },
                        "missing-native": {
                            "name": "missing-native",
                            "version": "1.0.0",
                            "path": str(Path(temporary_directory) / "missing"),
                        },
                    },
                }
            ]
            with (
                patch.object(collector, "TOOLS_ROOT", Path(temporary_directory)),
                patch.object(collector, "command_json", return_value=tree),
            ):
                packages = collector.collect_pnpm_packages("graph")

            self.assertEqual(set(packages), {("direct", "1.0.0"), ("nested", "1.0.0")})
            direct_package = packages[("direct", "1.0.0")]
            direct_names = {license_file.name for license_file in direct_package.files}
            self.assertEqual(
                direct_names,
                {"LICENSE", "NOTICE.md", "COPYRIGHT.md", "THIRD_PARTY_NOTICES.md"},
            )
            nested_package = packages[("nested", "1.0.0")]
            self.assertEqual(
                [file.name for file in nested_package.files], ["LICENSE.txt"]
            )

    def test_missing_required_package_is_an_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory) / "graph"
            create_package(root, "graph-root", "1.0.0", "UNLICENSED")
            tree = [
                {
                    "dependencies": {
                        "missing": {"version": "1.0.0", "path": str(root / "missing")}
                    }
                }
            ]
            with (
                patch.object(collector, "TOOLS_ROOT", Path(temporary_directory)),
                patch.object(collector, "command_json", return_value=tree),
                self.assertRaises(collector.LicenseCollectionError),
            ):
                collector.collect_pnpm_packages("graph")


class RegistryAndRuntimeTests(unittest.TestCase):
    def test_deno_graph_selects_only_reached_jsr_packages(self) -> None:
        info = {
            "modules": [
                {"specifier": "https://jsr.io/@std/path/1.1.4/join.ts"},
                {"specifier": "https://jsr.io/@cliffy/command/1.1.0/mod.ts"},
                {"specifier": "file:///tool/server/cli.ts"},
            ]
        }
        with (
            patch.object(collector, "TOOLS_ROOT", Path("/tool")),
            patch.object(collector, "command_json", return_value=info),
        ):
            count, packages = collector.collect_deno_modules("graph")
        self.assertEqual(count, 3)
        self.assertEqual(
            packages,
            {("@std/path", "1.1.4"), ("@cliffy/command", "1.1.0")},
        )

    def test_jsr_license_bytes_are_saved_verbatim(self) -> None:
        license_text = b"MIT license body\n"

        def response(url: str) -> bytes:
            if url.endswith("/LICENSE"):
                return license_text
            if url.endswith("/deno.json"):
                return b'{"name":"@std/path","version":"1.1.4","license":"MIT"}'
            return b""

        with patch.object(collector, "fetch_bytes", side_effect=response):
            result = collector.collect_jsr_package("@std/path", "1.1.4")
        self.assertEqual(result.license, "MIT")
        self.assertEqual(result.files[0].content, license_text)
        self.assertEqual(
            result.files[0].source, "https://jsr.io/@std/path/1.1.4/LICENSE"
        )

    def test_v8_version_and_crate_version_come_from_pinned_sources(self) -> None:
        cargo_lock = b'[[package]]\nname = "v8"\nversion = "150.4.0"\n'
        with (
            patch.object(
                collector,
                "command_output",
                return_value="deno 2.9.7 (stable)\nv8 15.0.245.2-rusty\n",
            ),
            patch.object(collector, "fetch_bytes", return_value=cargo_lock),
        ):
            versions = collector.runtime_versions()
        self.assertEqual(versions[:3], ("2.9.7", "15.0.245", "150.4.0"))
        self.assertEqual(
            versions[3],
            "https://raw.githubusercontent.com/denoland/deno/v2.9.7/Cargo.lock",
        )

    def test_pnpm_cmd_uses_resolved_windows_launcher(self) -> None:
        with (
            patch.object(collector.os, "name", "nt"),
            patch.object(collector.shutil, "which", return_value="C:\\tools\\pnpm.cmd"),
            patch.object(
                collector.subprocess,
                "run",
                return_value=type("Result", (), {"stdout": "{}"})(),
            ) as run,
        ):
            output = collector.command_output(["pnpm", "list"], Path("."))
        self.assertEqual(output, "{}")
        self.assertTrue(run.call_args.kwargs["shell"])


class OutputTests(unittest.TestCase):
    def test_runtime_v8_license_is_decoded_and_saved(self) -> None:
        encoded = base64.b64encode(b"V8 license body\n")

        def response(url: str) -> bytes:
            if "chromium.googlesource.com/v8" in url:
                return encoded
            return b"MIT license body\n"

        with tempfile.TemporaryDirectory() as temporary_directory:
            output = Path(temporary_directory)
            with patch.object(collector, "fetch_bytes", side_effect=response):
                records = collector.write_runtime_licenses(
                    output, "2.9.7", "15.0.245", "150.4.0"
                )
            v8_record = records[-1]
            self.assertEqual(
                (output / v8_record["file"]).read_bytes(),
                b"V8 license body\n",
            )

    def test_package_licenses_copy_without_source_hashes(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = root / "package" / "LICENSE"
            source.parent.mkdir()
            source.write_text("package license", encoding="utf-8")
            package = collector.PackageLicense(
                "sample",
                "1.0.0",
                "MIT",
                "https://registry.example/sample.tgz",
                (
                    collector.LegalFile(
                        source, "LICENSE", None, "https://registry.example/LICENSE"
                    ),
                ),
            )
            records = collector.save_package_licenses(
                root / "output", {("sample", "1.0.0"): package}
            )
            saved = records[("sample", "1.0.0")]
            license_file = root / "output" / saved["license_files"][0]["file"]
            self.assertEqual(
                license_file.read_text(encoding="utf-8"), "package license"
            )
            self.assertNotIn("sha256", saved["license_files"][0])


if __name__ == "__main__":
    unittest.main()
