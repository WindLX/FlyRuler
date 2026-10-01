from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "packages/fly_ruler"


def main() -> None:
    result = subprocess.run(
        [
            "cargo",
            "metadata",
            "--manifest-path",
            str(PACKAGE / "rust/Cargo.toml"),
            "--locked",
            "--format-version",
            "1",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    metadata = json.loads(result.stdout)
    output = PACKAGE / "build/wheel-data/data/share/fly-ruler/licenses/fly-ruler-rust"
    if output.exists():
        shutil.rmtree(output)
    output.mkdir(parents=True)
    records = []
    for package in metadata["packages"]:
        if package["name"] == "fly_ruler_core":
            continue
        source = Path(package["manifest_path"]).parent
        legal = [
            path
            for path in source.rglob("*")
            if path.is_file()
            and path.name.lower().startswith(
                ("license", "copying", "copyright", "notice")
            )
        ]
        target = output / f"{package['name']}-{package['version']}"
        files = []
        for path in sorted(legal):
            relative = path.relative_to(source)
            destination = target / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, destination)
            files.append(destination.relative_to(output).as_posix())
        records.append(
            {
                "name": package["name"],
                "version": package["version"],
                "license": package["license"],
                "source": f"https://crates.io/crates/{package['name']}/{package['version']}",
                "files": files,
            }
        )
    (output / "manifest.json").write_text(
        json.dumps(records, ensure_ascii=False, indent=2) + "\n"
    )
    print(
        json.dumps(
            {
                "rust_packages": len(records),
                "license_files": sum(len(record["files"]) for record in records),
            }
        )
    )


if __name__ == "__main__":
    main()
