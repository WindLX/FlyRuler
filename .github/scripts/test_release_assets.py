"""Graph/Plot网页共同进入Python发行，不再构建独立工具包。"""

import unittest
from pathlib import Path


class ReleaseAssetTests(unittest.TestCase):
    def test_python_distributions_consume_shared_web_assets(self) -> None:
        workflow = (
            Path(__file__).resolve().parents[1] / "workflows/build-wheels.yml"
        ).read_text()
        self.assertIn("  web-assets:", workflow)
        self.assertIn("for frontend in graph plot", workflow)
        self.assertIn("runtime/graph/_static/", workflow)
        self.assertIn("runtime/plot/_static/", workflow)
        for job, following in (
            ("python-wheel", "python-sdist"),
            ("python-sdist", "publish-pypi"),
        ):
            section = workflow.split(f"  {job}:\n", 1)[1].split(f"  {following}:\n", 1)[
                0
            ]
            self.assertIn("needs: [workspace, version, web-assets]", section)
            self.assertIn("name: runtime-web-assets", section)
        self.assertNotIn("tool-bundles", workflow)
        self.assertNotIn("Build Plot binary", workflow)

    def test_manual_release_tags_do_not_trigger_actions(self) -> None:
        workflow = (
            Path(__file__).resolve().parents[1] / "workflows/build-wheels.yml"
        ).read_text()
        for tag in ("v0.1.4", "v0.1.5", "v0.1.6"):
            self.assertIn(f'"!{tag}"', workflow)

    def test_frontend_checks_do_not_run_deno(self) -> None:
        workflow = (
            Path(__file__).resolve().parents[1] / "workflows/check-workspace.yml"
        ).read_text()
        section = workflow.split("for tool in graph plot; do", 1)[1].split(
            "Documentation formatting", 1
        )[0]
        self.assertIn("pnpm build", section)
        self.assertIn('prepare_web.py "$tool"', section)
        self.assertNotIn("deno", section)


if __name__ == "__main__":
    unittest.main()
