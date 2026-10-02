from __future__ import annotations

import argparse
import json
import re
import subprocess
import tempfile
import zipfile
from pathlib import Path


def verify(wheel: Path) -> dict[str, object]:
    with zipfile.ZipFile(wheel) as archive:
        extensions = [
            name
            for name in archive.namelist()
            if name.startswith("fly_ruler_core/_core.") and name.endswith(".so")
        ]
        if len(extensions) != 1:
            raise RuntimeError("wheel must contain one Linux core extension")
        with tempfile.TemporaryDirectory(prefix="flyruler-glibc-") as directory:
            extension = Path(directory) / Path(extensions[0]).name
            extension.write_bytes(archive.read(extensions[0]))
            version_info = subprocess.run(
                ["readelf", "--version-info", str(extension)],
                check=True,
                capture_output=True,
                text=True,
            ).stdout
            versions = set(re.findall(r"GLIBC_(\d+\.\d+)", version_info))
            maximum = max(
                versions,
                key=lambda version: tuple(map(int, version.split("."))),
                default="none",
            )
            if maximum != "none" and tuple(map(int, maximum.split("."))) > (2, 28):
                raise RuntimeError(
                    f"core extension requires GLIBC_{maximum}, above 2.28"
                )
            dependencies = subprocess.run(
                ["ldd", str(extension)],
                check=True,
                capture_output=True,
                text=True,
            ).stdout
            if "not found" in dependencies:
                raise RuntimeError(
                    "core extension has an unresolved dynamic dependency"
                )
            return {
                "wheel": wheel.name,
                "extension": Path(extensions[0]).name,
                "maximum_glibc": maximum,
                "dynamic_dependencies_resolved": True,
            }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("wheel", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    evidence = verify(args.wheel.resolve())
    if args.out is not None:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "evidence.json").write_text(
            json.dumps(evidence, indent=2) + "\n", encoding="utf-8"
        )
    print(json.dumps(evidence, indent=2))


if __name__ == "__main__":
    main()
