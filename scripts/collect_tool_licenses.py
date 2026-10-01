#!/usr/bin/env python3

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import shutil
import subprocess
import tomllib
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
TOOLS_ROOT = REPOSITORY_ROOT / "packages" / "fly_ruler"
DEFAULT_OUTPUT = (
    TOOLS_ROOT
    / "build"
    / "wheel-data"
    / "data"
    / "share"
    / "fly-ruler"
    / "licenses"
    / "fly-ruler-tools"
)
LEGAL_PREFIXES = (
    "license",
    "notice",
    "copyright",
    "copying",
    "third_party",
    "third-party",
)
JSR_LICENSE_NAMES = ("LICENSE",)
type JsonObject = dict[str, object]


class LicenseCollectionError(RuntimeError):
    pass


@dataclass(frozen=True)
class LegalFile:
    source_path: Path | None
    name: str
    content: bytes | None
    source: str


@dataclass(frozen=True)
class PackageLicense:
    name: str
    version: str
    license: str
    source: str
    files: tuple[LegalFile, ...]


def object_value(value: object, description: str) -> JsonObject:
    if not isinstance(value, dict) or not all(isinstance(key, str) for key in value):
        raise LicenseCollectionError(f"invalid object for {description}")
    return value


def read_json(path: Path) -> JsonObject:
    try:
        value: object = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise LicenseCollectionError(f"could not read JSON file {path}") from error
    return object_value(value, str(path))


def command_output(command: list[str], cwd: Path) -> str:
    executable = shutil.which(command[0])
    if executable is None:
        raise LicenseCollectionError(f"required command is unavailable: {command[0]}")
    full_command = [executable, *command[1:]]
    use_shell = os.name == "nt" and Path(executable).suffix.lower() in {".cmd", ".bat"}
    try:
        result = subprocess.run(
            full_command,
            cwd=cwd,
            check=True,
            capture_output=True,
            text=True,
            shell=use_shell,
        )
    except (OSError, subprocess.CalledProcessError) as error:
        raise LicenseCollectionError(f"command failed: {command[0]}") from error
    return result.stdout


def command_json(command: list[str], cwd: Path) -> object:
    try:
        return json.loads(command_output(command, cwd))
    except json.JSONDecodeError as error:
        raise LicenseCollectionError(
            f"command returned invalid JSON: {command[0]}"
        ) from error


def package_manifest(directory: Path) -> JsonObject:
    return read_json(directory / "package.json")


def package_name(manifest: JsonObject, fallback: str) -> str:
    value = manifest.get("name", fallback)
    if not isinstance(value, str) or not value:
        raise LicenseCollectionError(f"invalid package name in {fallback}")
    return value


def package_version(manifest: JsonObject, fallback: str) -> str:
    value = manifest.get("version")
    if not isinstance(value, str) or not value:
        raise LicenseCollectionError(f"invalid package version in {fallback}")
    return value


def license_value(manifest: JsonObject) -> str:
    value = manifest.get("license", manifest.get("licenses", "unknown"))
    if isinstance(value, str):
        return value
    if isinstance(value, dict) and isinstance(value.get("type"), str):
        return value["type"]
    if isinstance(value, list):
        license_types = [
            item["type"]
            for item in value
            if isinstance(item, dict) and isinstance(item.get("type"), str)
        ]
        if license_types:
            return " OR ".join(license_types)
    return "unknown"


def package_legal_files(directory: Path, manifest: JsonObject) -> tuple[Path, ...]:
    candidates = {
        file_path
        for file_path in directory.rglob("*")
        if file_path.is_file()
        and file_path.name.lower().startswith(LEGAL_PREFIXES)
        and "node_modules" not in file_path.relative_to(directory).parts
    }
    license_field = manifest.get("license")
    if isinstance(license_field, str):
        match = re.fullmatch(
            r"\s*SEE LICENSE IN\s+(.+)\s*", license_field, re.IGNORECASE
        )
        if match:
            declared_file = directory / match.group(1)
            if declared_file.is_file():
                candidates.add(declared_file)
    return tuple(sorted(candidates))


def collect_pnpm_packages(tool: str) -> dict[tuple[str, str], PackageLicense]:
    tool_directory = TOOLS_ROOT / tool
    root_value = command_json(
        [
            "pnpm",
            "--dir",
            str(tool_directory),
            "list",
            "--prod",
            "--depth",
            "Infinity",
            "--json",
        ],
        REPOSITORY_ROOT,
    )
    if not isinstance(root_value, list) or len(root_value) != 1:
        raise LicenseCollectionError(
            f"pnpm returned an invalid production tree for {tool}"
        )
    root = object_value(root_value[0], f"pnpm production tree for {tool}")
    result: dict[tuple[str, str], PackageLicense] = {}

    def visit(node: JsonObject, node_directory: Path, seen: set[Path]) -> None:
        canonical_directory = node_directory.resolve()
        has_expanded_dependencies = any(
            isinstance(node.get(field), dict) and bool(node[field])
            for field in ("dependencies", "optionalDependencies")
        )
        if canonical_directory in seen and has_expanded_dependencies:
            return
        if has_expanded_dependencies:
            seen.add(canonical_directory)
        parent_manifest = package_manifest(canonical_directory)
        optional_value = parent_manifest.get("optionalDependencies", {})
        optional_names = optional_value if isinstance(optional_value, dict) else {}
        for field in ("dependencies", "optionalDependencies"):
            dependency_entries = node.get(field, {})
            if not isinstance(dependency_entries, dict):
                continue
            for dependency_key, dependency_value in dependency_entries.items():
                if not isinstance(dependency_key, str) or not isinstance(
                    dependency_value, dict
                ):
                    continue
                path_value = dependency_value.get("path")
                version_value = dependency_value.get("version")
                if not isinstance(path_value, str) or not isinstance(
                    version_value, str
                ):
                    if dependency_key in optional_names:
                        continue
                    raise LicenseCollectionError(
                        f"pnpm omitted a required package path for {dependency_key}"
                    )
                dependency_directory = Path(path_value)
                manifest_path = dependency_directory / "package.json"
                if not manifest_path.is_file():
                    if dependency_key in optional_names:
                        continue
                    raise LicenseCollectionError(
                        f"installed production package is missing: {dependency_directory}"
                    )
                manifest = package_manifest(dependency_directory)
                name = package_name(manifest, dependency_key)
                version = package_version(manifest, dependency_key)
                if version != version_value:
                    raise LicenseCollectionError(
                        f"pnpm reports {name}@{version_value}, package manifest has {version}"
                    )
                source_value = dependency_value.get("resolved")
                source = (
                    source_value
                    if isinstance(source_value, str)
                    else f"pnpm-lock.yaml: {name}@{version}"
                )
                files = tuple(
                    LegalFile(
                        file_path,
                        file_path.relative_to(dependency_directory).as_posix(),
                        None,
                        f"{source}#{file_path.relative_to(dependency_directory).as_posix()}",
                    )
                    for file_path in package_legal_files(dependency_directory, manifest)
                )
                result[(name, version)] = PackageLicense(
                    name, version, license_value(manifest), source, files
                )
                visit(dependency_value, dependency_directory, seen)

    visit(root, tool_directory, set())
    if not result:
        raise LicenseCollectionError(f"pnpm found no production packages for {tool}")
    return result


def collect_deno_modules(tool: str) -> tuple[int, set[tuple[str, str]]]:
    tool_directory = TOOLS_ROOT / tool
    info_value = command_json(
        [
            "deno",
            "info",
            "--json",
            "--config",
            "deno.jsonc",
            "--frozen-lockfile",
            "server/cli.ts",
        ],
        tool_directory,
    )
    info = object_value(info_value, f"Deno dependency graph for {tool}")
    modules_value = info.get("modules")
    if not isinstance(modules_value, list):
        raise LicenseCollectionError(
            f"Deno returned an invalid dependency graph for {tool}"
        )
    modules: set[tuple[str, str]] = set()
    for module_value in modules_value:
        if not isinstance(module_value, dict):
            continue
        specifier = module_value.get("specifier")
        if not isinstance(specifier, str):
            continue
        match = re.match(r"https://jsr\.io/(@[^/]+/[^/]+)/([^/]+)/", specifier)
        if match:
            modules.add((match.group(1), match.group(2)))
    if not modules:
        raise LicenseCollectionError(f"Deno returned no JSR modules for {tool}")
    return len(modules_value), modules


def fetch_bytes(url: str) -> bytes:
    request = urllib.request.Request(
        url,
        headers={"Accept": "*/*", "User-Agent": "FlyRuler-tool-license-collector/1.0"},
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.read()
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return b""
        raise LicenseCollectionError(
            f"could not retrieve legal file from {url}: HTTP {error.code}"
        ) from error
    except OSError as error:
        raise LicenseCollectionError(
            f"could not retrieve legal file from {url}"
        ) from error


def collect_jsr_package(name: str, version: str) -> PackageLicense:
    files: list[LegalFile] = []
    for filename in JSR_LICENSE_NAMES:
        source = f"https://jsr.io/{name}/{version}/{filename}"
        content = fetch_bytes(source)
        if content:
            files.append(LegalFile(None, filename, content, source))
    if not files:
        raise LicenseCollectionError(
            f"JSR package has no license file: {name}@{version}"
        )
    license_text = files[0].content.decode("utf-8") if files[0].content else ""
    title = next(
        (line.strip() for line in license_text.splitlines() if line.strip()), ""
    )
    license_name = "MIT" if title.lower().startswith("mit license") else title
    return PackageLicense(
        name,
        version,
        license_name or "see included license file",
        files[0].source,
        tuple(files),
    )


def runtime_versions() -> tuple[str, str, str, str]:
    output = command_output(["deno", "--version"], REPOSITORY_ROOT)
    deno_match = re.search(r"^deno (\S+)", output, re.MULTILINE)
    v8_match = re.search(r"^v8 (\d+\.\d+\.\d+)(?:\.\d+)?", output, re.MULTILINE)
    if deno_match is None or v8_match is None:
        raise LicenseCollectionError(
            "Deno --version output omitted the Deno or V8 version"
        )
    deno_version = deno_match.group(1)
    v8_version = v8_match.group(1)
    cargo_lock_url = (
        f"https://raw.githubusercontent.com/denoland/deno/v{deno_version}/Cargo.lock"
    )
    try:
        cargo_lock = tomllib.loads(fetch_bytes(cargo_lock_url).decode("utf-8"))
    except (UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        raise LicenseCollectionError(
            f"invalid Deno Cargo.lock at {cargo_lock_url}"
        ) from error
    packages = cargo_lock.get("package")
    if not isinstance(packages, list):
        raise LicenseCollectionError(
            f"Deno {deno_version} Cargo.lock has no package list"
        )
    v8_version_entry = next(
        (
            package.get("version")
            for package in packages
            if isinstance(package, dict) and package.get("name") == "v8"
        ),
        None,
    )
    if not isinstance(v8_version_entry, str):
        raise LicenseCollectionError(f"Deno {deno_version} Cargo.lock has no v8 crate")
    return deno_version, v8_version, v8_version_entry, cargo_lock_url


def write_runtime_licenses(
    output_directory: Path,
    deno_version: str,
    v8_version: str,
    v8_crate_version: str,
) -> list[JsonObject]:
    deno_base = f"https://raw.githubusercontent.com/denoland/deno/v{deno_version}"
    runtime_files = (
        (
            "Deno",
            deno_version,
            "MIT",
            f"{deno_base}/LICENSE.md",
            f"runtime/deno-{deno_version}/LICENSE.md",
            False,
        ),
        (
            "Deno bundled Undici",
            deno_version,
            "MIT",
            f"{deno_base}/cli/tsc/dts/node/undici/LICENSE",
            f"runtime/deno-{deno_version}/undici/LICENSE",
            False,
        ),
        (
            "Deno WebGPU extension",
            deno_version,
            "MIT",
            f"{deno_base}/ext/webgpu/LICENSE.md",
            f"runtime/deno-{deno_version}/webgpu/LICENSE.md",
            False,
        ),
        (
            "Rusty V8 bindings",
            v8_crate_version,
            "MIT",
            f"https://raw.githubusercontent.com/denoland/rusty_v8/v{v8_crate_version}/LICENSE",
            f"runtime/v8-{v8_version}/rusty_v8/LICENSE",
            False,
        ),
        (
            "V8 engine",
            v8_version,
            "BSD-3-Clause; upstream LICENSE describes included third-party components",
            f"https://chromium.googlesource.com/v8/v8/+/{v8_version}/LICENSE?format=TEXT",
            f"runtime/v8-{v8_version}/LICENSE",
            True,
        ),
    )
    records: list[JsonObject] = []
    for name, version, license_name, source, relative_file, encoded in runtime_files:
        content = fetch_bytes(source)
        if not content:
            raise LicenseCollectionError(
                f"official runtime license is missing: {source}"
            )
        if encoded:
            try:
                content = base64.b64decode(content)
            except ValueError as error:
                raise LicenseCollectionError(
                    f"invalid V8 license response: {source}"
                ) from error
        destination = output_directory / "files" / relative_file
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)
        records.append(
            {
                "name": name,
                "version": version,
                "license": license_name,
                "source": source,
                "file": destination.relative_to(output_directory).as_posix(),
            }
        )
    return records


def save_package_licenses(
    output_directory: Path,
    packages: dict[tuple[str, str], PackageLicense],
) -> dict[tuple[str, str], JsonObject]:
    records: dict[tuple[str, str], JsonObject] = {}
    for key, package in sorted(packages.items()):
        safe_name = package.name.removeprefix("@").replace("/", "__")
        package_files: list[JsonObject] = []
        for license_file in package.files:
            destination = (
                output_directory
                / "files"
                / "packages"
                / f"{safe_name}@{package.version}"
                / Path(license_file.name)
            )
            destination.parent.mkdir(parents=True, exist_ok=True)
            if license_file.source_path is not None:
                shutil.copy2(license_file.source_path, destination)
            elif license_file.content is not None:
                destination.write_bytes(license_file.content)
            else:
                raise LicenseCollectionError(
                    f"license file has no content: {license_file.name}"
                )
            package_files.append(
                {
                    "file": destination.relative_to(output_directory).as_posix(),
                    "source": license_file.source or package.source,
                }
            )
        records[key] = {
            "name": package.name,
            "version": package.version,
            "license": package.license,
            "source": package.source,
            "license_files": package_files,
        }
    return records


def write_notices(output_directory: Path, manifest: JsonObject) -> None:
    runtime = object_value(manifest["runtime"], "runtime manifest")
    runtime_files = runtime["license_files"]
    tools = manifest["tools"]
    if not isinstance(runtime_files, list) or not isinstance(tools, list):
        raise LicenseCollectionError("invalid generated license manifest")
    lines = [
        "# FlyRuler graph and plot third-party notices",
        "",
        f"Deno {runtime['deno_version']} and V8 {runtime['v8_version']} are included in the compiled tools.",
        "See `manifest.json` for exact package versions and upstream source paths.",
        "",
        "## Deno and V8 runtime",
        "",
    ]
    for value in runtime_files:
        item = object_value(value, "runtime license entry")
        lines.append(
            f"- {item['name']} {item['version']} ({item['license']}): `{item['file']}`"
        )
    for heading, key in (
        ("Deno runtime JavaScript modules", "deno_modules"),
        ("pnpm production dependency closures", "pnpm_packages"),
    ):
        lines.extend(("", f"## {heading}", ""))
        for tool_value in tools:
            tool = object_value(tool_value, "tool manifest")
            packages = tool[key]
            if not isinstance(packages, list):
                raise LicenseCollectionError(f"invalid {key} entries")
            lines.append(f"### {tool['name']}")
            lines.append("")
            for package_value in packages:
                package = object_value(package_value, "package manifest")
                license_files = package["license_files"]
                if not isinstance(license_files, list):
                    raise LicenseCollectionError("invalid package license file list")
                names = (
                    ", ".join(
                        f"`{object_value(file_value, 'license file')['file']}`"
                        for file_value in license_files
                    )
                    or "license expression is recorded in `manifest.json`"
                )
                lines.append(
                    f"- {package['name']} {package['version']} ({package['license']}): {names}"
                )
            lines.append("")
    (output_directory / "THIRD_PARTY_NOTICES.md").write_text(
        "\n".join(lines).rstrip() + "\n", encoding="utf-8"
    )


def collect(output_directory: Path = DEFAULT_OUTPUT) -> Path:
    if output_directory.exists():
        shutil.rmtree(output_directory)
    output_directory.mkdir(parents=True)
    deno_version, v8_version, v8_crate_version, cargo_lock_source = runtime_versions()
    runtime_licenses = write_runtime_licenses(
        output_directory, deno_version, v8_version, v8_crate_version
    )
    tool_packages: dict[
        str,
        tuple[
            dict[tuple[str, str], PackageLicense],
            int,
            set[tuple[str, str]],
        ],
    ] = {}
    all_packages: dict[tuple[str, str], PackageLicense] = {}
    deno_module_versions: set[tuple[str, str]] = set()
    for tool in ("graph", "plot"):
        pnpm_packages = collect_pnpm_packages(tool)
        module_count, module_versions = collect_deno_modules(tool)
        tool_packages[tool] = (pnpm_packages, module_count, module_versions)
        all_packages.update(pnpm_packages)
        deno_module_versions.update(module_versions)
    jsr_packages = {
        key: collect_jsr_package(*key) for key in sorted(deno_module_versions)
    }
    all_packages.update(jsr_packages)
    saved_packages = save_package_licenses(output_directory, all_packages)
    tools: list[JsonObject] = []
    for tool in ("graph", "plot"):
        pnpm_source_packages, module_count, jsr_source_packages = tool_packages[tool]
        pnpm_packages = [saved_packages[key] for key in sorted(pnpm_source_packages)]
        deno_packages = [saved_packages[key] for key in sorted(jsr_source_packages)]
        tools.append(
            {
                "name": tool,
                "pnpm_lock": f"packages/fly_ruler/{tool}/pnpm-lock.yaml",
                "pnpm_packages": pnpm_packages,
                "deno_lock": f"packages/fly_ruler/{tool}/deno.lock",
                "deno_graph_modules": module_count,
                "deno_modules": deno_packages,
            }
        )
    manifest: JsonObject = {
        "schema_version": 1,
        "runtime": {
            "deno_version": deno_version,
            "v8_version": v8_version,
            "v8_crate_version": v8_crate_version,
            "deno_cargo_lock": cargo_lock_source,
            "license_files": runtime_licenses,
            "source_review": {
                "deno_source_tag": f"v{deno_version}",
                "bundled_notice_inventory": "The upstream source archive has no aggregate third-party notices file; available Deno, Undici, WebGPU, Rusty V8, and V8 license files are listed above.",
            },
        },
        "tools": tools,
    }
    (output_directory / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    write_notices(output_directory, manifest)
    return output_directory


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Collect licenses for graph and plot tools."
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    output = collect(parser.parse_args().output.resolve())
    print(f"Collected tool licenses under {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
