from __future__ import annotations

import argparse
import os
import platform
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "packages" / "fly_ruler"
RUST_VERSION = "1.97.1"
MATURIN_VERSION = "1.15.0"


def build(output: Path, *, strip: bool, skip_tools: bool) -> None:
    output.mkdir(parents=True, exist_ok=True)
    if not skip_tools:
        subprocess.run(
            [sys.executable, str(ROOT / "scripts/build_tools.py"), "all"], check=True
        )
    subprocess.run(
        [sys.executable, str(ROOT / "scripts/collect_tool_licenses.py")], check=True
    )
    subprocess.run(
        [sys.executable, str(ROOT / "scripts/collect_rust_licenses.py")], check=True
    )
    tools = PACKAGE / "build" / "wheel-data" / "scripts"
    suffix = ".exe" if platform.system() == "Windows" else ""
    expected = {f"fr-graph{suffix}", f"fr-plot{suffix}"}
    if {path.name for path in tools.iterdir()} != expected or any(
        not path.is_file() for path in tools.iterdir()
    ):
        raise RuntimeError(
            "wheel scripts must contain exactly the two native executables"
        )
    env = os.environ.copy()
    if strip:
        env["CARGO_PROFILE_RELEASE_STRIP"] = "symbols"
    if platform.system() != "Linux":
        subprocess.run(
            [
                "maturin",
                "build",
                "--release",
                "--locked",
                "--out",
                str(output),
                "--interpreter",
                sys.executable,
            ],
            cwd=PACKAGE,
            env=env,
            check=True,
        )
        return
    architecture = {
        "x86_64": "x86_64",
        "amd64": "x86_64",
        "aarch64": "aarch64",
        "arm64": "aarch64",
    }[platform.machine().lower()]
    cache = PACKAGE / "build" / f"manylinux-{architecture}"
    cache.mkdir(parents=True, exist_ok=True)
    command = f"""
set -eu
export PATH=/cache/cargo/bin:$PATH
export CARGO_HOME=/cache/cargo RUSTUP_HOME=/cache/rustup CARGO_TARGET_DIR=/cache/target
export CARGO_ENCODED_RUSTFLAGS=''
if ! command -v rustup >/dev/null; then
    curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal --default-toolchain {RUST_VERSION}
fi
rustup toolchain install {RUST_VERSION} --profile minimal
rustup default {RUST_VERSION}
uv venv --python /opt/python/cp312-cp312/bin/python /cache/build-env --allow-existing
uv pip install --python /cache/build-env/bin/python maturin=={MATURIN_VERSION}
cd /io/packages/fly_ruler
/cache/build-env/bin/maturin build --release --locked --compatibility manylinux_2_28 --interpreter /opt/python/cp312-cp312/bin/python --out /out
"""
    subprocess.run(
        [
            "docker",
            "run",
            "--rm",
            "--user",
            f"{os.getuid()}:{os.getgid()}",
            "-e",
            "HOME=/cache",
            "-e",
            f"CARGO_PROFILE_RELEASE_STRIP={'symbols' if strip else 'none'}",
            "-v",
            f"{ROOT}:/io:ro",
            "-v",
            f"{cache}:/cache",
            "-v",
            f"{output}:/out",
            f"quay.io/pypa/manylinux_2_28_{architecture}",
            "bash",
            "-c",
            command,
        ],
        env=env,
        check=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=ROOT / "dist")
    parser.add_argument("--skip-tools", action="store_true")
    parser.add_argument("--unstripped", action="store_true")
    args = parser.parse_args()
    build(args.out.resolve(), strip=not args.unstripped, skip_tools=args.skip_tools)


if __name__ == "__main__":
    main()
