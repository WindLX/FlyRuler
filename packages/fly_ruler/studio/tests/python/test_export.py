"""Execute generated Matplotlib code against full Parquet and relocated data."""

import importlib.util
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

os.environ["MPLBACKEND"] = "Agg"
import matplotlib.pyplot as plt  # noqa: E402


class ExportRuntimeTests(unittest.TestCase):
    def test_original_points_styles_time_rules_and_relocation(self):
        with tempfile.TemporaryDirectory(prefix="fr-plot-python-") as temporary:
            root = Path(temporary)
            subprocess.run(
                [
                    "deno",
                    "run",
                    "--allow-read",
                    "--allow-write",
                    "--allow-env",
                    "--allow-ffi",
                    "tests/python/export_fixture.ts",
                    str(root),
                ],
                check=True,
            )

            def load(directory):
                spec = importlib.util.spec_from_file_location(
                    "exported_plot", directory / "plot.py"
                )
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                self.addCleanup(plt.close, module.fig)
                return module

            exported = load(root / "relative")
            dual = load(root / "dual")
            multi = load(root / "multi")
            self.assertEqual(len(multi.AXES[0].lines), 2)
            self.assertEqual(len(multi.AXES[0].lines[0].get_xdata()), 5000)
            self.assertEqual(len(multi.AXES[0].lines[1].get_xdata()), 5000)
            self.assertEqual((root / "multi/data/nested/run.parquet").is_file(), True)
            self.assertEqual((root / "multi/data/mirror/nested/run.parquet").is_file(), True)
            self.assertEqual(len(dual.fig.axes), 2)
            self.assertEqual(len(dual.fig.axes[1].lines[0].get_xdata()), 5000)
            self.assertEqual(dual.fig.axes[1].get_ylabel(), "Right axis")
            self.assertEqual(tuple(dual.fig.axes[1].get_ylim()), (-10, 10))
            self.assertEqual(
                [text.get_text() for text in dual.AXES[0].get_legend().get_texts()],
                ["Original", "Right"],
            )
            axis = exported.AXES[0]
            line = axis.lines[0]
            self.assertEqual(len(line.get_xdata()), 5000)
            self.assertAlmostEqual(line.get_xdata()[0], 10.8)
            self.assertAlmostEqual(line.get_xdata()[-1], 15.799)
            self.assertEqual(line.get_linestyle(), "--")
            self.assertEqual(line.get_label(), "Original")
            self.assertEqual(axis.get_title(), "Position")
            self.assertEqual(axis.get_xlabel(), "Elapsed (s)")
            self.assertEqual(tuple(axis.get_xlim()), (10.8, 15.8))
            self.assertEqual(tuple(axis.get_ylim()), (-2, 2))
            self.assertEqual(len(list((root / "portable/data").rglob("*.parquet"))), 1)
            self.assertAlmostEqual(
                load(root / "raw").AXES[0].lines[0].get_xdata()[0], 12
            )
            self.assertAlmostEqual(
                load(root / "start").AXES[0].lines[0].get_xdata()[0], 2
            )
            relocated = root / "relocated"
            shutil.move(root / "portable", relocated)
            shutil.rmtree(root / "original")
            moved = load(relocated)
            self.assertEqual(len(moved.AXES[0].lines[0].get_xdata()), 5000)
            subprocess.run(
                [
                    os.sys.executable,
                    str(relocated / "plot.py"),
                    "--output",
                    str(root / "figure.png"),
                ],
                check=True,
            )
            self.assertGreater((root / "figure.png").stat().st_size, 0)


if __name__ == "__main__":
    unittest.main()
