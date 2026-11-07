from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from griffe import Alias

from fly_ruler_docs.cli import build_parser
from fly_ruler_docs.reference.generate import generate_all
from fly_ruler_docs.reference.packages import load_package_roots
from fly_ruler_docs.reference.public_surface import (
    collect_modules,
    documented_modules,
    public_names,
)


class PackageSelectionTests(unittest.TestCase):
    def test_loader_returns_only_explicit_packages(self) -> None:
        roots = load_package_roots(["fly_ruler_core"])

        self.assertEqual(set(roots), {"fly_ruler_core"})

    def test_internal_modules_need_no_empty_export_declaration(self) -> None:
        root = load_package_roots(["fly_ruler_core"])["fly_ruler_core"]
        modules = {}
        collect_modules(root, modules)
        pages = documented_modules(root, modules)

        for path in (
            "fly_ruler_core.codegen.resources",
            "fly_ruler_core.codegen.casadi.resources",
            "fly_ruler_core.codegen.python",
            "fly_ruler_core.codegen.python.templates",
            "fly_ruler_core.runtime.torch",
            "fly_ruler_core.integrator",
        ):
            with self.subTest(module=path):
                module = modules[path]
                self.assertIsNone(module.exports)
                self.assertEqual(public_names(module), [])
                self.assertNotIn(path, pages)

        self.assertIn("fly_ruler_core.codegen", pages)
        self.assertIn("BackendProgram", public_names(pages["fly_ruler_core.codegen"]))

    def test_model_subset_resolves_core_and_std_cross_package_aliases(self) -> None:
        roots = load_package_roots(["fr_gtm"])
        root = roots["fr_gtm"]
        mass = root.members["components"].members["mass"]
        core_alias = mass.members["fr"]

        self.assertEqual(set(roots), {"fr_gtm"})
        if not isinstance(core_alias, Alias):
            self.fail("expected the source import to be represented by a Griffe alias")
        self.assertEqual(core_alias.final_target.path, "fly_ruler_core")

    def test_loader_rejects_unknown_packages(self) -> None:
        with self.assertRaisesRegex(ValueError, "unknown API package"):
            load_package_roots(["missing-package"])

    def test_cli_accepts_package_subsets_for_generation_and_drift(self) -> None:
        parser = build_parser()
        generate = parser.parse_args(
            ["gen-api", "--output", "/tmp/api", "--packages", "fly_ruler_core"]
        )
        drift = parser.parse_args(["api-drift", "--packages", "fly_ruler_core"])

        self.assertEqual(generate.packages, ["fly_ruler_core"])
        self.assertEqual(drift.packages, ["fly_ruler_core"])

    def test_subset_generation_preserves_unselected_output(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            unselected = output / "proto" / "parallel-work.md"
            unselected.parent.mkdir()
            unselected.write_text("preserve", encoding="utf-8")

            generate_all(output, packages=["fly_ruler_core"])

            self.assertEqual(unselected.read_text(encoding="utf-8"), "preserve")
            self.assertTrue((output / "core" / "targets.md").is_file())
            self.assertFalse((output / "std").exists())


if __name__ == "__main__":
    unittest.main()
