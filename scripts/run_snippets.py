from __future__ import annotations

import os
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SNIPPETS = (
    ("packages/fly_ruler_std", "core_minimal.py"),
    ("packages/fly_ruler_std", "std_runtime.py"),
    ("packages/fly_ruler_std", "codegen_project.py"),
    ("packages/fly_ruler_std", "coordinates_minimal.py"),
    ("packages/fly_ruler_rl", "rl_env_minimal.py"),
    ("packages/fly_ruler_rl", "rl_training_infrastructure.py"),
    ("packages/fly_ruler_rl", "rl_ppo_update.py"),
)


def main() -> None:
    for project, filename in SNIPPETS:
        snippet = ROOT / "fly_ruler_docs" / "docs" / "snippets" / filename
        command = [
            "uv",
            "run",
            "--directory",
            str(ROOT / project),
            "python",
            str(snippet),
        ]
        print(f"Running {filename} with {project}...")
        subprocess.run(command, check=True, env=os.environ | {"JAX_PLATFORMS": "cpu"})


if __name__ == "__main__":
    main()
