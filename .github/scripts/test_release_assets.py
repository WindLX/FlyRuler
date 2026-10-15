"""Exercise the release workflow's tool packaging with a small build fixture."""

import os
import subprocess
import sys
import tarfile
import textwrap
import unittest
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory


class ReleaseAssetTests(unittest.TestCase):
    def test_tool_bundles_contain_only_binaries_and_license(self) -> None:
        workflow = (
            Path(__file__).resolve().parents[1] / "workflows/build-wheels.yml"
        ).read_text()
        script = textwrap.dedent(
            workflow.split("python - <<'PY'\n", 1)[1].split("          PY\n", 1)[0]
        )
        windows = os.name == "nt"
        platform = "windows-x86_64" if windows else "linux-x86_64"
        binary_extension = ".exe" if windows else ""
        archive_extension = ".zip" if windows else ".tar.gz"
        with TemporaryDirectory() as directory:
            root = Path(directory)
            package = root / "packages/fly_ruler"
            package.mkdir(parents=True)
            (package / "LICENSE").write_text("fixture license\n")
            for tool in ("graph", "plot"):
                binary = package / tool / "bin" / f"fr-{tool}{binary_extension}"
                binary.parent.mkdir(parents=True)
                binary.write_bytes(f"fixture {tool}\n".encode())
                installer = package / tool / "scripts/install.sh"
                installer.parent.mkdir()
                installer.write_text("# source-only installer\n")
            subprocess.run(
                [sys.executable, "-c", script],
                cwd=root,
                env={
                    **os.environ,
                    "ASSET_PLATFORM": platform,
                    "RUNNER_TEMP": str(root),
                },
                check=True,
            )
            self.assertEqual(
                sorted(path.name for path in (root / "dist").iterdir()),
                [
                    f"fr-{tool}-{platform}{archive_extension}"
                    for tool in ("graph", "plot")
                ],
            )
            for tool in ("graph", "plot"):
                path = root / f"dist/fr-{tool}-{platform}{archive_extension}"
                if windows:
                    with zipfile.ZipFile(path) as archive:
                        members = archive.namelist()
                else:
                    with tarfile.open(path) as archive:
                        members = [member.name for member in archive if member.isfile()]
                self.assertEqual(
                    sorted(members),
                    [f"fr-{tool}/LICENSE", f"fr-{tool}/fr-{tool}{binary_extension}"],
                )


if __name__ == "__main__":
    unittest.main()
