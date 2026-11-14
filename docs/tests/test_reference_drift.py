from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fly_ruler_docs_tools.reference.drift import compare_api_trees


class CompareApiTreesTests(unittest.TestCase):
    def test_dirty_expected_page_matches_generated_content_without_git_state(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            expected = root / "expected"
            generated = root / "generated"
            expected.mkdir()
            generated.mkdir()
            page = Path("core/targets.md")
            (expected / page).parent.mkdir()
            (generated / page).parent.mkdir()
            current_content = "# targets\n\nupdated by the user\n"
            (expected / page).write_text(current_content, encoding="utf-8")
            (generated / page).write_text(current_content, encoding="utf-8")

            self.assertEqual(compare_api_trees(expected, generated), [])

    def test_dirty_expected_page_differs_from_generated_content(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            expected = root / "expected"
            generated = root / "generated"
            expected.mkdir()
            generated.mkdir()
            page = Path("core/targets.md")
            (expected / page).parent.mkdir()
            (generated / page).parent.mkdir()
            (expected / page).write_text("# local edit\n", encoding="utf-8")
            (generated / page).write_text("# generated source\n", encoding="utf-8")

            self.assertEqual(
                compare_api_trees(expected, generated),
                ["page contents differ: core/targets.md"],
            )


if __name__ == "__main__":
    unittest.main()
