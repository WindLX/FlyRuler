from __future__ import annotations

import argparse
import os
import platform
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("wheel_directory", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    architecture = {
        "x86_64": "x86_64",
        "amd64": "x86_64",
        "aarch64": "aarch64",
        "arm64": "aarch64",
    }[platform.machine().lower()]
    output = args.out.resolve()
    output.mkdir(parents=True, exist_ok=True)
    wheels = args.wheel_directory.resolve()
    wheel = next(wheels.glob("*.whl"))
    with tempfile.TemporaryDirectory(prefix="flyruler-verification-only-") as temporary:
        bundle = Path(temporary)
        (bundle / "scripts").mkdir()
        acceptance = bundle / "packages/fly_ruler/tests/release"
        acceptance.mkdir(parents=True)
        shutil.copy2(
            ROOT / "scripts/verify_wheel.py", bundle / "scripts/verify_wheel.py"
        )
        shutil.copy2(
            ROOT / "packages/fly_ruler/tests/release/acceptance.py",
            acceptance / "acceptance.py",
        )
        command = f"""
set -eu
export PATH=/opt/python/cp312-cp312/bin:/opt/python/cp313-cp313/bin:/opt/python/cp314-cp314/bin:$PATH
export UV_LINK_MODE=copy
mkdir -p /results/cache
/opt/python/cp312-cp312/bin/python /verification/scripts/verify_wheel.py /wheels/{wheel.name} --out /results --python 3.12 --installer uv
"""
        subprocess.run(
            [
                "docker",
                "run",
                "--rm",
                "--user",
                f"{os.getuid()}:{os.getgid()}",
                "-e",
                "HOME=/results/cache",
                "-v",
                f"{bundle}:/verification:ro",
                "-v",
                f"{wheels}:/wheels:ro",
                "-v",
                f"{output}:/results",
                f"quay.io/pypa/manylinux_2_28_{architecture}",
                "bash",
                "-c",
                command,
            ],
            check=True,
        )


if __name__ == "__main__":
    main()
