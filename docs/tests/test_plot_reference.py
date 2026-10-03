"""Regression for AST-generated Plot script contracts and subset generation."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fly_ruler_docs.cli import build_parser
from fly_ruler_docs.errors import ToolUnavailableError
from fly_ruler_docs.reference.drift import compare_api_trees
from fly_ruler_docs.reference.generate import generate_all
from fly_ruler_docs.reference.plot import render_plot_reference

SOURCE = """
/** Entry <unit>. */
export type PlotScript = (context: PlotContext) => PlotView | Promise<PlotView>;
export interface PlotContext { sources: Source[]; }
export interface Source { id: string; }
export interface PlotView extends Partial<Preferences> {
  /** Current view value. */
  value: Nested | null;
}
export interface Preferences { theme?: 'light' | 'dark'; }
export interface Nested { next?: Nested; amount: number; }
export const DEFAULT_MAX_POINTS = 1600;
export interface UnrelatedUiState { menu: boolean; }
"""


class PlotReferenceTests(unittest.TestCase):
    def test_complete_dependency_closure_jsdoc_and_source_change(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "types.ts"
            source.write_text(SOURCE, encoding="utf-8")
            first = render_plot_reference(source)
            self.assertIn("## `PlotScript`", first)
            self.assertIn("## `Source`", first)
            self.assertIn("## `Preferences`", first)
            self.assertIn("Current view value.", first)
            self.assertIn("&lt;unit&gt;", first)
            self.assertIn("Nested \\| null", first)
            self.assertNotIn("UnrelatedUiState", first)
            self.assertIn("#default-max-points", first)
            source.write_text(
                SOURCE.replace("amount: number;", "\n/** New unit. */\nunit?: string;"),
                encoding="utf-8",
            )
            changed = render_plot_reference(source)
            self.assertIn("New unit.", changed)
            self.assertNotEqual(first, changed)
            expected = Path(temporary) / "expected"
            actual = Path(temporary) / "actual"
            (expected / "plot").mkdir(parents=True)
            (actual / "plot").mkdir(parents=True)
            (expected / "plot/index.md").write_text(first, encoding="utf-8")
            (actual / "plot/index.md").write_text(changed, encoding="utf-8")
            self.assertEqual(
                compare_api_trees(expected, actual),
                ["page contents differ: plot/index.md"],
            )

    def test_missing_entry_declaration_is_an_explicit_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "types.ts"
            source.write_text("export interface PlotView {}", encoding="utf-8")
            with self.assertRaisesRegex(
                ToolUnavailableError, "Missing script API declaration"
            ):
                render_plot_reference(source)

    def test_plot_subset_is_supported_and_preserves_python_output(self) -> None:
        parser = build_parser()
        self.assertEqual(
            parser.parse_args(["gen-api", "--packages", "plot"]).packages, ["plot"]
        )
        self.assertEqual(
            parser.parse_args(["api-drift", "--packages", "plot"]).packages, ["plot"]
        )
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            (output / "core").mkdir()
            kept = output / "core/user.md"
            kept.write_text("preserve", encoding="utf-8")
            generate_all(output, packages=["plot"])
            generated = (output / "plot/index.md").read_text(encoding="utf-8")
            self.assertIn("## `PlotView`", generated)
            self.assertIn("artifactRoots", generated)
            self.assertIn("## `AxisSide`", generated)
            self.assertEqual(kept.read_text(encoding="utf-8"), "preserve")


if __name__ == "__main__":
    unittest.main()
