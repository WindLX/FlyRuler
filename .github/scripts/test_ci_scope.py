"""Regression coverage for changed-file CI scope selection."""

import unittest

from ci_scope import select_checks


class ScopeTests(unittest.TestCase):
    def test_records_need_no_runtime(self) -> None:
        self.assertFalse(
            any(select_checks(["itemark-records/items/IM-95.md"]).values())
        )

    def test_plot_and_shared_ui_only_run_toolkit(self) -> None:
        checks = select_checks(["packages/fly_ruler/plot/src/style.css"])
        self.assertEqual([key for key, value in checks.items() if value], ["toolkit"])
        self.assertTrue(select_checks(["packages/fly_ruler/ui/src/ui.css"])["toolkit"])

    def test_docs_do_not_trigger_models(self) -> None:
        checks = select_checks(["docs/guide/components/plot.md"])
        self.assertEqual([key for key, value in checks.items() if value], ["docs"])

    def test_docs_python_is_also_linted(self) -> None:
        checks = select_checks(["docs/src/fly_ruler_docs/cli.py"])
        self.assertTrue(checks["docs"])
        self.assertTrue(checks["python"])

    def test_unknown_configuration_selects_all_static_checks(self) -> None:
        self.assertTrue(all(select_checks([".gitmodules"]).values()))

    def test_python_and_rust_are_independent(self) -> None:
        self.assertTrue(select_checks(["models/fr_gtm/src/fr_gtm/system.py"])["python"])
        self.assertFalse(select_checks(["models/fr_gtm/src/fr_gtm/system.py"])["rust"])
        self.assertTrue(select_checks(["packages/fly_ruler/rust/src/lib.rs"])["rust"])

    def test_workflow_and_shared_dependencies_run_all_static_checks(self) -> None:
        for path in (".github/workflows/check-workspace.yml", "uv.lock", "justfile"):
            with self.subTest(path=path):
                self.assertTrue(all(select_checks([path]).values()))


if __name__ == "__main__":
    unittest.main()
