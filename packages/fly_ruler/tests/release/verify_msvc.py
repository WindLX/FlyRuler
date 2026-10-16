"""构建 Windows/MSVC 验证镜像，离线执行验收并导出日志与报告。

从任意目录运行：python verify_msvc.py --output results-msvc。
Docker 当前 context 必须连接 Windows daemon；无需挂载工作区或安装本机 MSVC。
"""

from __future__ import annotations

import argparse
import json
import subprocess
import uuid
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[2]
DOCKERFILE = PACKAGE / "tests/release/windows_msvc/Dockerfile"


def verify(output: Path, *, image: str, base_image: str | None, isolation: str | None):
    info = subprocess.run(
        ["docker", "info", "--format", "{{.OSType}}"],
        check=True,
        capture_output=True,
        text=True,
    )
    if info.stdout.strip() != "windows":
        raise RuntimeError(
            f"Docker daemon is {info.stdout.strip()!r}, not Windows. "
            "Select a Windows Docker context (Windows host/VM); no image was built."
        )
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    build = [
        "docker",
        "build",
        "--memory",
        "4g",
        "--tag",
        image,
        "--file",
        str(DOCKERFILE),
    ]
    run = ["docker", "run", "--network", "none", "--memory", "4g"]
    if isolation is not None:
        build += ["--isolation", isolation]
        run += ["--isolation", isolation]
    if base_image is not None:
        build += ["--build-arg", f"WINDOWS_IMAGE={base_image}"]
    build += [str(PACKAGE)]
    with (output / "image-build.log").open("w", encoding="utf-8") as log:
        subprocess.run(build, check=True, stdout=log, stderr=subprocess.STDOUT)
    container = "flyruler-msvc-" + uuid.uuid4().hex[:12]
    run += ["--name", container, image]
    with (output / "acceptance.log").open("w", encoding="utf-8") as log:
        result = subprocess.run(run, stdout=log, stderr=subprocess.STDOUT)
    copied = subprocess.run(["docker", "cp", f"{container}:C:/report/.", str(output)])
    if result.returncode != 0 or copied.returncode != 0:
        raise RuntimeError(
            f"MSVC verification failed; see {output}. "
            f"Container {container} was retained for diagnosis. "
            f"run={result.returncode}, copy={copied.returncode}"
        )
    report = json.loads((output / "report.json").read_text(encoding="utf-8"))
    if (
        report["status"] != "passed"
        or report["platform"] != "Windows"
        or len(report["cases"]) != 4
        or any(case["status"] != "passed" for case in report["cases"])
    ):
        raise RuntimeError(
            f"Incomplete MSVC acceptance; container {container} retained"
        )
    subprocess.run(["docker", "rm", container], check=True)
    print(f"MSVC native scalar/batch, both resource modes: passed. Report: {output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--image", default="flyruler-msvc:local")
    parser.add_argument(
        "--base-image", help="Override the Windows base for host compatibility"
    )
    parser.add_argument("--isolation", choices=("process", "hyperv"))
    args = parser.parse_args()
    verify(
        args.output,
        image=args.image,
        base_image=args.base_image,
        isolation=args.isolation,
    )


if __name__ == "__main__":
    main()
