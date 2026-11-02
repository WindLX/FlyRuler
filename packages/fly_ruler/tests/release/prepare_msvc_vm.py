"""准备 dockur Windows VM 的独立源码快照、OEM 安装入口和持久化目录。"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

PACKAGE = Path(__file__).resolve().parents[2]
VALIDATION = PACKAGE / "tests/release/windows_msvc"


def prepare(
    output: Path, *, image: str, binutils_installer: Path | None = None
) -> None:
    """创建新目录；不覆盖已有虚拟机或混入宿主二进制。"""
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    oem = output / "oem"
    oem.mkdir()
    (output / "exchange").mkdir()
    (output / "storage").mkdir()
    shutil.copytree(
        VALIDATION, oem / "validation", ignore=shutil.ignore_patterns("__pycache__")
    )
    shutil.copy2(VALIDATION / "vm-install.bat", oem / "install.bat")
    shutil.copy2(VALIDATION / "vm-bootstrap.ps1", oem / "vm-bootstrap.ps1")
    if binutils_installer is not None:
        shutil.copy2(binutils_installer, oem / "binutils-installer.exe")
    excluded = {"target", "__pycache__", ".git"}
    with ZipFile(oem / "source.zip", "w", compression=ZIP_DEFLATED) as archive:
        for root in ("python", "rust"):
            for path in sorted((PACKAGE / root).rglob("*")):
                relative = path.relative_to(PACKAGE)
                if (
                    path.is_file()
                    and not excluded.intersection(relative.parts)
                    and path.suffix not in {".so", ".pyd", ".pyc", ".dll", ".dylib"}
                    and path.name != "AGENTS.md"
                ):
                    archive.write(path, relative)
        for name in ("pyproject.toml", "build_backend.py", "README.md", "LICENSE"):
            archive.write(PACKAGE / name, name)
    revision = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=PACKAGE,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    changes = subprocess.run(
        ["git", "status", "--short", "--", "python", "rust", "pyproject.toml"],
        cwd=PACKAGE,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.splitlines()
    (oem / "snapshot.json").write_text(
        json.dumps(
            {"revision": revision, "working_changes": changes, "image": image}, indent=2
        )
        + "\n"
    )
    # JSON strings are valid YAML scalars; image is never interpreted as shell text.
    (output / "compose.yaml").write_text(
        "services:\n  windows:\n    image: " + json.dumps(image) + "\n"
        "    environment:\n      VERSION: '11'\n      RAM_SIZE: '8G'\n"
        "      CPU_CORES: '4'\n      DISK_SIZE: '96G'\n"
        "    devices:\n      - /dev/kvm\n      - /dev/net/tun\n"
        "    cap_add:\n      - NET_ADMIN\n"
        "    ports:\n      - '127.0.0.1:8006:8006'\n"
        "      - '127.0.0.1:3389:3389/tcp'\n      - '127.0.0.1:3389:3389/udp'\n"
        "    volumes:\n      - ./storage:/storage\n      - ./exchange:/shared\n"
        "      - ./oem:/oem:ro\n    stop_grace_period: 2m\n"
    )
    print(
        f"Prepared {output}; start with "
        f"docker compose -f {output / 'compose.yaml'} up -d"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument(
        "--image", required=True, help="Use an inspected dockur image digest"
    )
    parser.add_argument(
        "--binutils-installer",
        type=Path,
        help="Official w64devkit 2.5.0 x64 installer downloaded on the host",
    )
    args = parser.parse_args()
    prepare(args.output, image=args.image, binutils_installer=args.binutils_installer)


if __name__ == "__main__":
    main()
