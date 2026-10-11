"""根门禁保留覆盖，并在同一次调用中只执行一次文档静态检查。"""

import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]


class GateRecipeTests(unittest.TestCase):
    def test_docs_are_complete_without_repeating_static_checks(self) -> None:
        for recipe in ("pre-commit", "test-docs"):
            with self.subTest(recipe=recipe):
                result = subprocess.run(
                    ["just", "--dry-run", recipe],
                    cwd=ROOT,
                    check=True,
                    text=True,
                    capture_output=True,
                )
                commands = (result.stdout + result.stderr).splitlines()
                self.assertEqual(commands.count("cd docs && just check"), 1)
                self.assertEqual(
                    commands.count("cd docs && uv run fr-docs api-drift"), 1
                )
                self.assertIn(
                    "cd docs && uv run python -m unittest discover -s tests", commands
                )
                self.assertIn("cd docs && just _diagrams _snippets", commands)
                self.assertNotIn("cd docs && just test", commands)


if __name__ == "__main__":
    unittest.main()
