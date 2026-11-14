from __future__ import annotations

import argparse
import email
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import tomllib
import zipfile
from pathlib import Path
from typing import Literal

from template_inventory import CODEGEN_TEMPLATES

PACKAGE = Path(__file__).resolve().parents[2]
ACCEPTANCE = PACKAGE / "tests/release/acceptance.py"


def inspect_wheel(wheel: Path) -> dict[str, object]:
    config = tomllib.loads((PACKAGE / "pyproject.toml").read_text(encoding="utf-8"))
    expected_version = config["project"]["version"]
    with zipfile.ZipFile(wheel) as archive:
        entries = archive.infolist()
        names = {item.filename for item in entries}
        metadata_name = next(
            name for name in names if name.endswith(".dist-info/METADATA")
        )
        metadata = email.message_from_bytes(archive.read(metadata_name))
        if metadata["Name"] != "fly-ruler" or metadata["Version"] != expected_version:
            raise RuntimeError("unexpected distribution name or version")
        if metadata["License-Expression"] != "MIT":
            raise RuntimeError("missing MIT license expression")
        for package in ("fly_ruler_core", "fly_ruler_std", "fly_ruler_docs"):
            for suffix in ("__init__.py", "py.typed"):
                if f"{package}/{suffix}" not in names:
                    raise RuntimeError(f"missing {package}/{suffix}")
        extensions = [
            name
            for name in names
            if name.startswith("fly_ruler_core/_core.")
            and name.endswith((".so", ".pyd"))
        ]
        if len(extensions) != 1:
            raise RuntimeError("wheel must contain one native extension")
        if "fly_ruler_core/_core.pyi" not in names:
            raise RuntimeError("native extension stub is missing")
        for resource in (
            "fly_ruler_core/codegen/resources.py",
            "fly_ruler_core/_numeric/jax.py",
            "fly_ruler_core/codegen/python/templates/resource_cubic.jinja2",
            "fly_ruler_core/codegen/python/templates/casadi_block_functions.jinja2",
        ):
            if resource not in names:
                raise RuntimeError(f"codegen implementation is missing: {resource}")
        for tool, prefix in (
            ("graph", "fly_ruler_std/runtime/graph/_static/"),
            ("plot", "fly_ruler_std/runtime/plot/_static/"),
            ("docs", "fly_ruler_docs/_static/"),
        ):
            if prefix + "index.html" not in names or not any(
                name.startswith(prefix + "assets/") and name.endswith(".js")
                for name in names
            ):
                raise RuntimeError(f"wheel is missing {tool.title()} web assets")
        entry_points = archive.read(
            next(name for name in names if name.endswith(".dist-info/entry_points.txt"))
        ).decode()
        for command, target in (
            ("fr-graph", "fly_ruler_std.runtime.graph.cli:app"),
            ("fr-docs", "fly_ruler_docs.cli:_main"),
        ):
            if f"{command}={target}" not in entry_points.replace(" ", ""):
                raise RuntimeError(f"wheel is missing {command} Python entry point")
        templates = [name for name in names if name.endswith(".jinja2")]
        if set(templates) != set(CODEGEN_TEMPLATES):
            missing = sorted(set(CODEGEN_TEMPLATES) - set(templates))
            extra = sorted(set(templates) - set(CODEGEN_TEMPLATES))
            raise RuntimeError(
                f"codegen template inventory mismatch: missing={missing}, extra={extra}"
            )
        forbidden = [
            name
            for name in names
            if name.startswith("graph/")
            or name.endswith((".pth", ".pyc", "/AGENTS.md"))
            or Path(name).name in {"fr-graph", "fr-graph.exe", "fr-plot", "fr-plot.exe"}
            or ".data/scripts/" in name
            or (
                "examples" in Path(name).parts
                and not (
                    name.startswith("fly_ruler_docs/_static/")
                    and name.endswith(".html")
                )
            )
            or any(
                part
                in {
                    "__pycache__",
                    "target",
                    "node_modules",
                    "studio",
                    "fly_ruler_ros2",
                    "fly_ruler_docs_tools",
                    "tests",
                    "benchmarks",
                    "third-party",
                }
                for part in Path(name).parts
            )
        ]
        if forbidden:
            raise RuntimeError(
                f"wheel contains development/cache payloads: {forbidden[:5]}"
            )
        if not any(".dist-info/licenses/LICENSE" in name for name in names):
            raise RuntimeError("distribution license is missing")
        contributions = sorted(
            (
                {
                    "path": item.filename,
                    "installed_bytes": item.file_size,
                    "compressed_bytes": item.compress_size,
                }
                for item in entries
            ),
            key=lambda item: item["compressed_bytes"],
            reverse=True,
        )
        return {
            "wheel": wheel.name,
            "compressed_bytes": wheel.stat().st_size,
            "installed_bytes": sum(item.file_size for item in entries),
            "pypi_default_limit_bytes": 100_000_000,
            "pypi_size_blocked": wheel.stat().st_size > 100_000_000,
            "templates": len(templates),
            "largest_entries": contributions[:10],
        }


def run_acceptance(
    python: Path,
    program: Path,
    work: Path,
    mode: str,
    backend: str,
    env: dict[str, str],
    skip_native: bool,
) -> dict[str, object]:
    command = [
        str(python),
        str(program),
        "--work-dir",
        str(work),
        "--mode",
        mode,
        "--backend",
        backend,
    ]
    if skip_native:
        command.append("--skip-native")
    result = subprocess.run(
        command,
        cwd=program.parent,
        env=env,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if result.returncode != 0:
        # 验收脚本的摘要级事件（含原生构建日志尾部）走 stdout，traceback 走 stderr。
        # 此前只捕获 stdout 且不落盘，CI 便只能看到一行 CalledProcessError。
        sys.stderr.write(f"acceptance failed: {' '.join(command)}\n")
        sys.stderr.write(result.stdout)
        sys.stderr.write(result.stderr)
        sys.stderr.flush()
        raise subprocess.CalledProcessError(result.returncode, command)
    if result.stderr:
        sys.stderr.write(result.stderr)
    return json.loads(result.stdout.splitlines()[-1])


def native_versions(
    venv: Path, *, profile: Literal["local", "release"] = "release"
) -> dict[str, str]:
    artifacts = list(venv.rglob("fly_ruler_core/_core*.so"))
    evidence = {}
    import re

    for artifact in artifacts:
        result = subprocess.run(
            ["readelf", "--version-info", str(artifact)],
            check=True,
            text=True,
            capture_output=True,
        )
        versions = set(re.findall(r"GLIBC_(\d+\.\d+)", result.stdout))
        maximum = (
            max(versions, key=lambda version: tuple(map(int, version.split("."))))
            if versions
            else "none"
        )
        if (
            profile == "release"
            and maximum != "none"
            and tuple(map(int, maximum.split("."))) > (2, 28)
        ):
            raise RuntimeError(f"{artifact.name} requires GLIBC_{maximum}, above 2.28")
        dependencies = subprocess.run(
            ["ldd", str(artifact)], check=True, text=True, capture_output=True
        )
        if "not found" in dependencies.stdout:
            raise RuntimeError(f"missing runtime dependency for {artifact.name}")
        evidence[str(artifact.relative_to(venv))] = maximum
    if not artifacts:
        raise RuntimeError("installed wheel has no core extension to inspect")
    return evidence


def jax_skip_reason(skip_jax: bool) -> str | None:
    """返回跳过 `[jax]` 额外依赖校验的原因，None 表示需要校验。

    Intel macOS 上 `jaxlib` 没有与 `jax>=0.11.2` 解析结果匹配的轮子
    （该平台的 `jaxlib` 最高只到 0.4.x），装 `fly-ruler[jax]` 必然失败。
    这是上游的平台缺口，不是本项目的发布产物缺陷，
    因此在 Intel macOS 上跳过该项并用 `--backend casadi` 完成其余验收。
    """
    if skip_jax:
        return "requested with --skip-jax"
    if sys.platform == "darwin" and platform.machine() == "x86_64":
        return (
            "jaxlib has no macOS x86_64 wheel for the version resolved from "
            "`jax>=0.11.2`, so the [jax] extra cannot be installed on Intel macOS"
        )
    return None


def verify(
    wheel: Path,
    output: Path,
    versions: list[str],
    installers: list[str],
    skip_native: bool,
    skip_jax: bool,
    profile: Literal["local", "release"] = "release",
) -> None:
    summary = inspect_wheel(wheel)
    summary["verification_profile"] = profile
    summary["maximum_glibc_allowed"] = "2.28" if profile == "release" else None
    reason = jax_skip_reason(skip_jax)
    if reason is not None and not skip_jax:
        print(f"skipping the [jax] verification: {reason}", file=sys.stderr)
    skip_jax = reason is not None
    summary["jax_extra"] = "skipped" if reason is not None else "verified"
    if reason is not None:
        summary["jax_extra_reason"] = reason
    output.mkdir(parents=True, exist_ok=True)
    summary["environments"] = []
    for version in versions:
        for installer in installers:
            label = f"py{version}-{installer}"
            directory = output / label
            directory.mkdir(exist_ok=False)
            program = directory / "acceptance.py"
            shutil.copy2(ACCEPTANCE, program)
            venv = directory / "venv"
            subprocess.run(
                ["uv", "venv", "--seed", "--python", version, str(venv)], check=True
            )
            windows = os.name == "nt"
            bin_directory = venv / ("Scripts" if windows else "bin")
            python = bin_directory / ("python.exe" if windows else "python")
            install = (
                [str(python), "-m", "pip", "install"]
                if installer == "pip"
                else ["uv", "pip", "install", "--python", str(python)]
            )
            install_env = os.environ.copy()
            install_env["UV_LINK_MODE"] = "copy"
            subprocess.run([*install, str(wheel)], check=True, env=install_env)
            env = os.environ.copy()
            for key in ("PYTHONPATH", "VIRTUAL_ENV", "UV_PROJECT", "PYTHONHOME"):
                env.pop(key, None)
            env["PATH"] = str(bin_directory) + os.pathsep + env["PATH"]
            env["PYTHONNOUSERSITE"] = "1"
            cache = directory / "user-data"
            cache.mkdir()
            env["XDG_DATA_HOME"] = str(cache)
            env["XDG_CACHE_HOME"] = str(directory / "app-cache")
            env["JAX_PLATFORMS"] = "cpu"
            env["JAX_ENABLE_X64"] = "true"
            env["XLA_PYTHON_CLIENT_PREALLOCATE"] = "false"
            import_check = subprocess.run(
                [
                    str(python),
                    "-c",
                    "\n".join(
                        (
                            "import importlib.util, json, sys",
                            "import fly_ruler_core, fly_ruler_std",
                            "from fly_ruler_core import _core",
                            "from fly_ruler_std.runtime.env import NumpyEnv",
                            "print(json.dumps({",
                            "    'core': fly_ruler_core.__file__,",
                            "    'std': fly_ruler_std.__file__,",
                            "    'native': _core.__file__,",
                            "    'env_without_jax': 'jax' not in sys.modules,",
                            "    'rl_absent': (",
                            "        importlib.util.find_spec('fly_ruler_rl') is None",
                            "    ),",
                            "    'sdk_absent': all(",
                            "        importlib.util.find_spec(name) is None",
                            "        for name in (",
                            "            'fly_stick',",
                            "            'fly_ruler_proto_python',",
                            "            'fly_ruler_px4',",
                            "        )",
                            "    ),",
                            "}))",
                        )
                    ),
                ],
                cwd=directory,
                env=env,
                check=True,
                text=True,
                capture_output=True,
            )
            imports = json.loads(import_check.stdout)
            if (
                not imports["sdk_absent"]
                or not imports["env_without_jax"]
                or not imports["rl_absent"]
                or any(
                    not Path(imports[name]).resolve().is_relative_to(venv)
                    for name in ("core", "std", "native")
                )
            ):
                raise RuntimeError("installed imports depend on source or SDK packages")
            basic = run_acceptance(
                python, program, directory / "basic", "basic", "numpy", env, skip_native
            )
            abi = (
                native_versions(venv, profile=profile)
                if sys.platform.startswith("linux")
                else {}
            )
            backend = "casadi" if skip_jax else "all"
            if not skip_jax:
                subprocess.run(
                    [*install, f"fly-ruler[jax] @ {wheel.as_uri()}"],
                    check=True,
                    env=install_env,
                )
            complete = run_acceptance(
                python,
                program,
                directory / "complete",
                "all",
                backend,
                env,
                skip_native,
            )
            entry = {
                "label": label,
                "imports": imports,
                "basic": basic,
                "native_glibc_requirements": abi,
                "all_backends": complete,
            }
            summary["environments"].append(entry)
            (output / "evidence.json").write_text(
                json.dumps(summary, ensure_ascii=False, indent=2) + "\n"
            )
    print(json.dumps(summary, ensure_ascii=False))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("wheel", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--python", action="append", dest="versions")
    parser.add_argument(
        "--installer", choices=("pip", "uv"), action="append", dest="installers"
    )
    parser.add_argument(
        "--profile",
        choices=("local", "release"),
        default="release",
        help="local: host functional acceptance; release: also enforce GLIBC <= 2.28",
    )
    parser.add_argument("--inspect-only", action="store_true")
    parser.add_argument("--skip-native", action="store_true")
    parser.add_argument("--skip-jax", action="store_true")
    args = parser.parse_args()
    wheel = args.wheel.resolve()
    if args.inspect_only:
        print(json.dumps(inspect_wheel(wheel), ensure_ascii=False, indent=2))
        return
    output = (
        args.out.resolve()
        if args.out
        else Path(tempfile.mkdtemp(prefix="flyruler-wheel-"))
    )
    verify(
        wheel,
        output,
        args.versions or ["3.12", "3.13", "3.14"],
        args.installers or ["pip", "uv"],
        args.skip_native,
        args.skip_jax,
        args.profile,
    )


if __name__ == "__main__":
    main()
