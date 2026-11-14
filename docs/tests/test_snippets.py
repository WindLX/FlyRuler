"""教学源选择使用真实页面路径，而非递归执行代码池的所有文件。"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fly_ruler_docs_tools.runtime import snippets


class SnippetSelectionTests(unittest.TestCase):
    def test_only_referenced_package_scripts_are_selected_once(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            docs = root / "docs"
            pool = root / "packages/fly_ruler/examples"
            (docs / "guide").mkdir(parents=True)
            (docs / "dev").mkdir()
            pool.mkdir(parents=True)
            main = pool / "hybrid_system.py"
            main.write_text("print('mainline')\n")
            (pool / "unreferenced_helper.py").write_text(
                "raise RuntimeError('helper')\n"
            )
            (docs / "guide/start.md").write_text(
                "<<< @/../packages/fly_ruler/examples/hybrid_system.py#plant\n"
            )
            (docs / "dev/runtime.md").write_text(
                "<<< @/../packages/fly_ruler/examples/hybrid_system.py#step\n"
            )
            (docs / "examples").mkdir()
            extra = pool / "first_order.py"
            extra.write_text("print('first lesson')\n")
            (docs / "examples/index.md").write_text(
                "<<< @/../packages/fly_ruler/examples/first_order.py#lesson\n"
                "<<< @/../packages/fly_ruler/examples/hybrid_system.py#plant\n"
            )
            (docs / "errors").mkdir()
            recovery = pool / "recovery.py"
            recovery.write_text("print('recovery')\n")
            (docs / "errors/index.md").write_text(
                "<<< @/../packages/fly_ruler/examples/recovery.py\n"
            )
            with patch.multiple(snippets, DOCS_ROOT=docs, EXAMPLES_DIR=pool):
                self.assertEqual(snippets.examples(None), [extra, main, recovery])
                self.assertEqual(snippets.examples("hybrid"), [main])
                self.assertEqual(snippets.examples("helper"), [])

    def test_missing_source_is_retained_for_reporting(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            docs = root / "docs"
            pool = root / "packages/fly_ruler/examples"
            (docs / "guide").mkdir(parents=True)
            (docs / "dev").mkdir()
            pool.mkdir(parents=True)
            (docs / "guide/start.md").write_text(
                "<<< @/../packages/fly_ruler/examples/missing.py#plant\n"
            )
            with patch.multiple(snippets, DOCS_ROOT=docs, EXAMPLES_DIR=pool):
                self.assertEqual(snippets.examples(None), [pool / "missing.py"])
