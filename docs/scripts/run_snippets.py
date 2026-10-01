from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    with TemporaryDirectory(prefix="flyruler-docs-") as directory:
        subprocess.run(
            [
                sys.executable,
                str(ROOT / "docs/examples/hybrid_recording.py"),
                "--output",
                directory,
            ],
            check=True,
            env=os.environ | {"JAX_PLATFORMS": "cpu", "JAX_ENABLE_X64": "true"},
        )


if __name__ == "__main__":
    main()
