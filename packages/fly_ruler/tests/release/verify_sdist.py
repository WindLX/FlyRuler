from __future__ import annotations

import argparse
import json
import tarfile
from pathlib import Path, PurePosixPath

from template_inventory import CODEGEN_TEMPLATES


def inspect_sdist(sdist: Path) -> dict[str, object]:
    with tarfile.open(sdist, "r:gz") as archive:
        names = [member.name for member in archive.getmembers() if member.isfile()]
    relative = [PurePosixPath(name).parts[1:] for name in names]
    forbidden_roots = {
        "graph",
        "plot",
        "studio",
        "fly_ruler_ros2",
        "scripts",
        "tests",
        "examples",
        "build",
        "benchmarks",
        "third-party",
    }
    forbidden = [
        str(PurePosixPath(*parts))
        for parts in relative
        if parts and parts[0] in forbidden_roots
    ]
    if forbidden:
        raise RuntimeError(
            f"sdist contains excluded tools or development files: {forbidden[:5]}"
        )
    required = (
        "build_backend.py",
        "python/fly_ruler_std/runtime/graph/_static/index.html",
        "python/fly_ruler_std/runtime/plot/_static/index.html",
        "LICENSE",
        "pyproject.toml",
        "rust/Cargo.toml",
        "rust/Cargo.lock",
        "rust/src/lib.rs",
        "python/fly_ruler_core/__init__.py",
        "python/fly_ruler_core/py.typed",
        "python/fly_ruler_std/__init__.py",
        "python/fly_ruler_std/py.typed",
        "python/fly_ruler_docs/__init__.py",
        "python/fly_ruler_docs/cli.py",
        "python/fly_ruler_docs/server.py",
        "python/fly_ruler_docs/py.typed",
        "python/fly_ruler_docs/_static/index.html",
        "python/fly_ruler_core/_core.pyi",
        "python/fly_ruler_core/codegen/resources.py",
        "python/fly_ruler_core/_numeric/jax.py",
        "python/fly_ruler_core/codegen/python/templates/resource_cubic.jinja2",
        "python/fly_ruler_core/codegen/python/templates/casadi_block_functions.jinja2",
    )
    file_set = {str(PurePosixPath(*parts)) for parts in relative}
    missing = [path for path in required if path not in file_set]
    if missing:
        raise RuntimeError(f"sdist is missing core source files: {missing}")
    templates = [path for path in file_set if path.endswith(".jinja2")]
    expected_templates = {f"python/{name}" for name in CODEGEN_TEMPLATES}
    if set(templates) != expected_templates:
        missing_templates = sorted(expected_templates - set(templates))
        extra_templates = sorted(set(templates) - expected_templates)
        raise RuntimeError(
            f"codegen template inventory mismatch: missing={missing_templates}, "
            f"extra={extra_templates}"
        )
    return {"sdist": sdist.name, "files": len(names), "templates": len(templates)}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("sdist", type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect_sdist(args.sdist.resolve()), indent=2))


if __name__ == "__main__":
    main()
