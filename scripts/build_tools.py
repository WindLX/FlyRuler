#!/usr/bin/env python3
"""Build the graph and plot Deno tools into the FlyRuler wheel data tree."""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Literal

type ToolName = Literal["graph", "plot"]

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
TOOLS_ROOT = REPOSITORY_ROOT / "packages" / "fly_ruler"
OUTPUT_DIRECTORY = TOOLS_ROOT / "build" / "wheel-data" / "scripts"


class BuildError(RuntimeError):
    """An expected input or build artifact is unavailable."""


def native_target() -> tuple[str, str, str, str]:
    system = platform.system()
    machine = platform.machine().lower()
    architecture = {
        "x86_64": "x64",
        "amd64": "x64",
        "aarch64": "arm64",
        "arm64": "arm64",
    }.get(machine)
    if architecture is None:
        raise BuildError(f"unsupported build architecture: {machine}")
    targets = {
        ("Linux", "x64"): ("x86_64-unknown-linux-gnu", "linux-x64", "so", "linux"),
        ("Linux", "arm64"): ("aarch64-unknown-linux-gnu", "linux-arm64", "so", "linux"),
        ("Darwin", "x64"): ("x86_64-apple-darwin", "darwin-x64", "dylib", "macos"),
        ("Darwin", "arm64"): ("aarch64-apple-darwin", "darwin-arm64", "dylib", "macos"),
        ("Windows", "x64"): ("x86_64-pc-windows-msvc", "win32-x64", "dll", "windows"),
    }
    try:
        target, duckdb_platform, library_extension, os_name = targets[
            (system, architecture)
        ]
    except KeyError as error:
        raise BuildError(
            f"unsupported build platform: {system} {architecture}"
        ) from error
    return target, duckdb_platform, library_extension, os_name


def executable_name(tool: ToolName) -> str:
    suffix = ".exe" if platform.system() == "Windows" else ""
    return f"fr-{tool}{suffix}"


def run(command: list[str], *, cwd: Path) -> None:
    executable = shutil.which(command[0])
    if executable is None:
        raise BuildError(f"required command is unavailable: {command[0]}")
    use_shell = os.name == "nt" and Path(executable).suffix.lower() in {".cmd", ".bat"}
    subprocess.run([executable, *command[1:]], cwd=cwd, check=True, shell=use_shell)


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


def ignored_runtime_package_entries(names: list[str]) -> set[str]:
    ignored_directories = {
        ".github",
        "benchmark",
        "benchmarks",
        "coverage",
        "docs",
        "examples",
        "test",
        "tests",
        "__tests__",
    }
    ignored_files = {
        ".npmignore",
        "changelog",
        "changes",
        "contributing",
    }
    legal_prefixes = (
        "license",
        "notice",
        "copyright",
        "copying",
        "third_party",
        "third-party",
    )
    return {
        name
        for name in names
        if name == "node_modules"
        or name.lower() in ignored_directories
        or name.lower().split(".", maxsplit=1)[0] in ignored_files
        or (
            name.lower().startswith("readme")
            and not name.lower().startswith(legal_prefixes)
        )
        or (
            name.lower().endswith(".md") and not name.lower().startswith(legal_prefixes)
        )
        or name.lower().endswith(".map")
    }


def copy_runtime_package(
    source_directory: Path,
    node_modules: Path,
    selected_optional_dependencies: frozenset[str] | None = None,
) -> Path:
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
        ignore=lambda _directory, names: ignored_runtime_package_entries(names),
    )

    copied_manifest = read_package_manifest(destination)
    child_node_modules = destination / "node_modules"
    dependencies = package_dependencies(copied_manifest, "dependencies")
    for dependency_name in dependencies:
        dependency = resolve_installed_package(source_directory, dependency_name)
        if dependency is None:
            raise BuildError(
                f"required runtime package {dependency_name} is not installed"
            )
        copy_runtime_package(
            dependency, child_node_modules, selected_optional_dependencies
        )
    for dependency_name in package_dependencies(
        copied_manifest, "optionalDependencies"
    ):
        if (
            selected_optional_dependencies is not None
            and dependency_name not in selected_optional_dependencies
        ):
            continue
        dependency = resolve_installed_package(source_directory, dependency_name)
        if dependency is None:
            continue
        copy_runtime_package(
            dependency, child_node_modules, selected_optional_dependencies
        )
    return destination


def copy_plot_runtime_dependencies(
    source: Path, staging: Path, duckdb_platform: str, library_extension: str
) -> tuple[Path, ...]:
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
        selected_optional_dependencies = frozenset(
            {f"@duckdb/node-bindings-{duckdb_platform}"}
        )
        copy_runtime_package(
            installed, staging_node_modules, selected_optional_dependencies
        )

    native_modules = [
        module
        for module in staging_node_modules.rglob("duckdb.node")
        if f"node-bindings-{duckdb_platform}" in module.parts
    ]
    if len(native_modules) != 1:
        raise BuildError(
            f"expected one installed DuckDB binding for {duckdb_platform}, found {len(native_modules)}"
        )
    duckdb_directory = native_modules[0].parent
    native_module = duckdb_directory / "duckdb.node"
    native_libraries = tuple(
        path
        for path in duckdb_directory.iterdir()
        if path.is_file() and path.suffix.lower() == f".{library_extension}"
    )
    if not native_module.is_file():
        raise BuildError(f"DuckDB runtime artifact is missing: {native_module}")
    if not native_libraries:
        raise BuildError(f"DuckDB runtime library is missing from {duckdb_directory}")
    return (native_module, *native_libraries)


def check_native_dependencies(path: Path) -> None:
    system = platform.system()
    if system == "Linux":
        command = ["ldd", str(path)]
    elif system == "Darwin":
        command = ["otool", "-L", str(path)]
    elif system == "Windows":
        command = ["dumpbin", "/DEPENDENTS", str(path)]
    else:
        raise BuildError(f"native dependency checks are unsupported on {system}")
    try:
        result = subprocess.run(command, check=True, capture_output=True, text=True)
    except FileNotFoundError as error:
        raise BuildError(
            f"native dependency checker is unavailable: {command[0]}"
        ) from error
    missing: list[str] = []
    if system == "Linux":
        missing = [
            line.strip() for line in result.stdout.splitlines() if "not found" in line
        ]
    elif system == "Darwin":
        for line in result.stdout.splitlines()[1:]:
            library = line.strip().split(" (compatibility version", maxsplit=1)[0]
            if library.startswith(("/System/Library/", "/usr/lib/")):
                continue
            if library.startswith("@loader_path/"):
                candidate = path.parent / library.removeprefix("@loader_path/")
            elif library.startswith("@executable_path/"):
                candidate = path.parent / library.removeprefix("@executable_path/")
            elif library.startswith("@rpath/"):
                candidate = path.parent / Path(library).name
            else:
                candidate = Path(library)
            if not candidate.exists():
                missing.append(library)
    else:
        dependencies = [
            line.strip()
            for line in result.stdout.splitlines()
            if line.strip().lower().endswith(".dll")
        ]
        search_directories = [
            path.parent,
            Path(sys.prefix),
            Path(sys.executable).parent,
        ]
        search_directories.extend(
            Path(directory)
            for directory in os.environ.get("PATH", "").split(os.pathsep)
            if directory
        )
        windows_directory = os.environ.get("WINDIR")
        if windows_directory:
            search_directories.extend(
                (Path(windows_directory) / "System32", Path(windows_directory))
            )
        missing = [
            name
            for name in dependencies
            if not any((directory / name).is_file() for directory in search_directories)
        ]
    if missing:
        raise BuildError(
            f"native dependencies are missing for {path}: {', '.join(missing)}"
        )


def stage_tool(tool: ToolName) -> Path:
    source = TOOLS_ROOT / tool
    target, duckdb_platform, library_extension, _os_name = native_target()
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

    output_name = executable_name(tool)
    output_path = OUTPUT_DIRECTORY / output_name
    with tempfile.TemporaryDirectory(prefix=f"flyruler-{tool}-") as temporary_directory:
        staging = Path(temporary_directory)
        shutil.copytree(source / "server", staging / "server")
        shutil.copytree(source / "dist", staging / "dist")
        shutil.copy2(source / "deno.jsonc", staging / "deno.jsonc")
        shutil.copy2(source / "package.json", staging / "package.json")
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
            native_artifacts = copy_plot_runtime_dependencies(
                source, staging, duckdb_platform, library_extension
            )

        if native_artifacts is not None:
            for artifact in native_artifacts:
                check_native_dependencies(artifact)

        OUTPUT_DIRECTORY.mkdir(parents=True, exist_ok=True)
        command = [
            "deno",
            "compile",
            "--target",
            target,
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
    native_target()
    # Deno self-extracts beside the executable. Keep known run caches outside
    # wheel scripts, whose entries must be executable files.
    OUTPUT_DIRECTORY.mkdir(parents=True, exist_ok=True)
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
    for entry in OUTPUT_DIRECTORY.iterdir():
        if entry.is_dir():
            shutil.rmtree(entry)
        else:
            entry.unlink()
    for tool in tools:
        print(f"Building {tool}...")
        output = stage_tool(tool)
        print(f"Built {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
