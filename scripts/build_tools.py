#!/usr/bin/env python3
"""Build the graph and plot Deno tools into the FlyRuler wheel data tree."""

from __future__ import annotations

import argparse
import json
import platform
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Literal

type ToolName = Literal["graph", "plot"]

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
TOOLS_ROOT = REPOSITORY_ROOT / "packages" / "fly_ruler"
OUTPUT_DIRECTORY = TOOLS_ROOT / "build" / "wheel-data" / "scripts"


class BuildError(RuntimeError):
    """An expected input or build artifact is unavailable."""


def require_linux_x86_64() -> None:
    if platform.system() != "Linux" or platform.machine() not in {"x86_64", "amd64"}:
        raise BuildError("build_tools.py currently supports Linux x86_64 only")


def run(command: list[str], *, cwd: Path) -> None:
    subprocess.run(command, cwd=cwd, check=True)


def locked_importer_version(lockfile: Path, package_name: str) -> str:
    lines = lockfile.read_text(encoding="utf-8").splitlines()
    key = (
        f"      '{package_name}':"
        if package_name.startswith("@")
        else f"      {package_name}:"
    )
    try:
        package_index = lines.index(key)
    except ValueError as error:
        raise BuildError(
            f"{package_name} is not a direct dependency in {lockfile}"
        ) from error
    version_line = lines[package_index + 2]
    prefix = "        version: "
    if not version_line.startswith(prefix):
        raise BuildError(f"{package_name} has no resolved version in {lockfile}")
    return version_line.removeprefix(prefix)


def read_package_manifest(package_directory: Path) -> dict[str, object]:
    manifest_path = package_directory / "package.json"
    try:
        value = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise BuildError(f"could not read package manifest {manifest_path}") from error
    if not isinstance(value, dict):
        raise BuildError(f"package manifest is not an object: {manifest_path}")
    return value


def package_field(
    manifest: dict[str, object], name: str, package_directory: Path
) -> str:
    value = manifest.get(name)
    if not isinstance(value, str):
        raise BuildError(f"package manifest has no string {name}: {package_directory}")
    return value


def package_dependencies(manifest: dict[str, object], name: str) -> dict[str, str]:
    value = manifest.get(name, {})
    if not isinstance(value, dict):
        raise BuildError(f"package manifest field {name} is not an object")
    dependencies: dict[str, str] = {}
    for dependency_name, version in value.items():
        if not isinstance(dependency_name, str) or not isinstance(version, str):
            raise BuildError(f"package manifest has invalid {name} entry")
        dependencies[dependency_name] = version
    return dependencies


def resolve_installed_package(package_directory: Path, name: str) -> Path | None:
    current = package_directory
    while True:
        if current.name == "node_modules":
            candidate = current / name
        else:
            candidate = current / "node_modules" / name
        if candidate.exists():
            return candidate.resolve()
        if current.parent == current:
            return None
        current = current.parent


def package_destination(node_modules: Path, package_name: str) -> Path:
    path_parts = package_name.split("/")
    if any(part in {"", ".", ".."} for part in path_parts):
        raise BuildError(f"invalid package name: {package_name}")
    return node_modules.joinpath(*path_parts)


def copy_runtime_package(source_directory: Path, node_modules: Path) -> Path:
    manifest = read_package_manifest(source_directory)
    name = package_field(manifest, "name", source_directory)
    version = package_field(manifest, "version", source_directory)
    destination = package_destination(node_modules, name)
    if destination.exists():
        existing = read_package_manifest(destination)
        if package_field(existing, "version", destination) != version:
            raise BuildError(
                f"multiple versions of {name} need an explicit package layout"
            )
        return destination

    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(
        source_directory,
        destination,
        ignore=lambda _directory, names: {
            name for name in names if name == "node_modules"
        },
    )

    copied_manifest = read_package_manifest(destination)
    child_node_modules = destination / "node_modules"
    dependencies = package_dependencies(copied_manifest, "dependencies")
    optional_dependencies = package_dependencies(
        copied_manifest, "optionalDependencies"
    )
    for dependency_name in (*dependencies, *optional_dependencies):
        dependency = resolve_installed_package(source_directory, dependency_name)
        if dependency is None:
            if dependency_name in dependencies:
                raise BuildError(
                    f"required runtime package {dependency_name} is not installed"
                )
            continue
        copy_runtime_package(dependency, child_node_modules)
    return destination


def copy_plot_runtime_dependencies(source: Path, staging: Path) -> tuple[Path, Path]:
    lockfile = source / "pnpm-lock.yaml"
    expected_versions = {
        "@duckdb/node-api": locked_importer_version(lockfile, "@duckdb/node-api"),
        "zod": locked_importer_version(lockfile, "zod"),
    }
    staging_node_modules = staging / "node_modules"
    for name, expected_version in expected_versions.items():
        installed = resolve_installed_package(source, name)
        if installed is None:
            raise BuildError(f"runtime package {name} is not installed under {source}")
        manifest = read_package_manifest(installed)
        actual_version = package_field(manifest, "version", installed)
        if actual_version != expected_version:
            raise BuildError(
                f"{name} is {actual_version}, but pnpm-lock.yaml resolves {expected_version}"
            )
        copy_runtime_package(installed, staging_node_modules)

    native_modules = list(staging_node_modules.rglob("duckdb.node"))
    if len(native_modules) != 1:
        raise BuildError(
            f"expected one installed Linux x86_64 DuckDB binding, found {len(native_modules)}"
        )
    duckdb_directory = native_modules[0].parent
    native_module = duckdb_directory / "duckdb.node"
    shared_library = duckdb_directory / "libduckdb.so"
    for artifact in (native_module, shared_library):
        if not artifact.is_file():
            raise BuildError(f"DuckDB runtime artifact is missing: {artifact}")
    return native_module, shared_library


def check_native_dependencies(path: Path) -> None:
    result = subprocess.run(
        ["ldd", str(path)],
        check=True,
        capture_output=True,
        text=True,
    )
    missing = [
        line.strip() for line in result.stdout.splitlines() if "not found" in line
    ]
    if missing:
        raise BuildError(
            f"native dependencies are missing for {path}: {', '.join(missing)}"
        )


def stage_tool(tool: ToolName) -> Path:
    source = TOOLS_ROOT / tool
    if not (source / "server").is_dir():
        raise BuildError(f"tool server source is missing: {source / 'server'}")
    run(
        ["pnpm", "--dir", str(source), "install", "--frozen-lockfile"],
        cwd=REPOSITORY_ROOT,
    )
    run(["pnpm", "--dir", str(source), "build"], cwd=REPOSITORY_ROOT)
    if not (source / "dist" / "index.html").is_file():
        raise BuildError(
            f"frontend build did not create {source / 'dist' / 'index.html'}"
        )

    output_name = f"fr-{tool}"
    output_path = OUTPUT_DIRECTORY / output_name
    with tempfile.TemporaryDirectory(prefix=f"flyruler-{tool}-") as temporary_directory:
        staging = Path(temporary_directory)
        shutil.copytree(source / "server", staging / "server")
        shutil.copytree(source / "dist", staging / "dist")
        shutil.copy2(source / "deno.jsonc", staging / "deno.jsonc")
        shutil.copy2(source / "version.json", staging / "version.json")
        plot_types = source / "src" / "types"
        if tool == "plot":
            shutil.copytree(plot_types, staging / "src" / "types")
        lockfile = source / "deno.lock"
        if lockfile.is_file():
            shutil.copy2(lockfile, staging / "deno.lock")

        native_artifacts: tuple[Path, Path] | None = None
        if tool == "plot":
            config_path = staging / "deno.jsonc"
            config = config_path.read_text(encoding="utf-8")
            locked_zod = locked_importer_version(source / "pnpm-lock.yaml", "zod")
            locked_duckdb = locked_importer_version(
                source / "pnpm-lock.yaml", "@duckdb/node-api"
            )
            config = re.sub(
                r'("zod":\s*)"npm:zod@[^"]+"', rf'\1"npm:zod@{locked_zod}"', config
            )
            config = re.sub(
                r'("@duckdb/node-api":\s*)"npm:@duckdb/node-api@[^"]+"',
                rf'\1"npm:@duckdb/node-api@{locked_duckdb}"',
                config,
            )
            config_path.write_text(config, encoding="utf-8")
            native_artifacts = copy_plot_runtime_dependencies(source, staging)
            package_json = {
                "private": True,
                "type": "module",
                "dependencies": {
                    "@duckdb/node-api": locked_duckdb,
                    "zod": locked_zod,
                },
            }
            (staging / "package.json").write_text(
                json.dumps(package_json, indent=2) + "\n",
                encoding="utf-8",
            )

        if native_artifacts is not None:
            for artifact in native_artifacts:
                check_native_dependencies(artifact)

        OUTPUT_DIRECTORY.mkdir(parents=True, exist_ok=True)
        command = [
            "deno",
            "compile",
            "--frozen-lockfile",
            "--include",
            "dist/",
            "--self-extracting",
            "--allow-read",
            "--allow-net",
        ]
        if tool == "plot":
            command.extend(["--allow-write", "--allow-env", "--allow-ffi"])
        command.extend(["-o", str(output_path), "server/cli.ts"])
        run(command, cwd=staging)
        if not output_path.is_file():
            raise BuildError(f"Deno did not create the executable {output_path}")
        check_native_dependencies(output_path)
        with tempfile.TemporaryDirectory(
            prefix=f"flyruler-{tool}-help-"
        ) as help_directory:
            help_working_directory = Path(help_directory)
            help_executable = help_working_directory / output_name
            shutil.copy2(output_path, help_executable)
            run([str(help_executable), "--help"], cwd=help_working_directory)
    return output_path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tool", choices=("graph", "plot", "all"))
    arguments = parser.parse_args()
    require_linux_x86_64()
    # Deno self-extracts beside the executable. Keep known run caches outside
    # wheel scripts, whose entries must be executable files.
    for name in (".fr-graph", ".fr-plot"):
        cache = OUTPUT_DIRECTORY / name
        if cache.is_dir():
            cache_root = TOOLS_ROOT / "build" / "tool-cache"
            cache_root.mkdir(parents=True, exist_ok=True)
            preserved = Path(tempfile.mkdtemp(prefix=name + "-", dir=cache_root))
            shutil.move(cache, preserved / name)
    tools: tuple[ToolName, ...] = (
        ("graph", "plot") if arguments.tool == "all" else (arguments.tool,)
    )
    for tool in tools:
        print(f"Building {tool}...")
        output = stage_tool(tool)
        print(f"Built {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
