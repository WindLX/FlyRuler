from __future__ import annotations

import io
import tarfile
import tomllib
import zipfile
from pathlib import Path

import pytest
from template_inventory import CODEGEN_TEMPLATES
from verify_sdist import inspect_sdist
from verify_wheel import inspect_wheel

PACKAGE = Path(__file__).resolve().parents[2]
VERSION = tomllib.loads((PACKAGE / "pyproject.toml").read_text(encoding="utf-8"))[
    "project"
]["version"]


def write_wheel(
    path: Path,
    *,
    include_tool: str | None = None,
    version: str = VERSION,
    omit_resource: str | None = None,
) -> Path:
    dist_info = f"fly_ruler-{version}.dist-info"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(
            f"{dist_info}/METADATA",
            f"Name: fly-ruler\nVersion: {version}\nLicense-Expression: MIT\n",
        )
        archive.writestr(f"{dist_info}/licenses/LICENSE", "MIT\n")
        for package in ("fly_ruler_core", "fly_ruler_std", "fly_ruler_docs"):
            archive.writestr(f"{package}/__init__.py", "\n")
            archive.writestr(f"{package}/py.typed", "\n")
        archive.writestr("fly_ruler_core/_core.cpython-312-x86_64-linux-gnu.so", b"so")
        archive.writestr("fly_ruler_core/_core.pyi", "\n")
        for name in CODEGEN_TEMPLATES:
            if name != omit_resource:
                archive.writestr(name, "{{ value }}\n")
        for resource in (
            "fly_ruler_core/codegen/resources.py",
            "fly_ruler_core/_numeric/jax.py",
        ):
            if resource != omit_resource:
                archive.writestr(resource, "\n")
        for resource in (
            "fly_ruler_docs/_static/index.html",
            "fly_ruler_docs/_static/assets/main.js",
            "fly_ruler_std/runtime/graph/_static/index.html",
            "fly_ruler_std/runtime/plot/_static/index.html",
            "fly_ruler_std/runtime/plot/_static/assets/main.js",
            "fly_ruler_std/runtime/graph/_static/assets/main.js",
        ):
            if resource != omit_resource:
                archive.writestr(resource, "web")
        archive.writestr(
            f"{dist_info}/entry_points.txt",
            "[console_scripts]\nfr-graph = fly_ruler_std.runtime.graph.cli:app\n"
            "fr-docs = fly_ruler_docs.cli:_main\n",
        )
        if include_tool:
            archive.writestr(include_tool, b"tool")
    return path


def test_wheel_inspection_accepts_core_std_payload(tmp_path: Path) -> None:
    wheel = write_wheel(
        tmp_path / f"fly_ruler-{VERSION}-cp312-cp312-manylinux_2_28_x86_64.whl"
    )
    evidence = inspect_wheel(wheel)
    assert evidence["templates"] == len(CODEGEN_TEMPLATES)
    assert evidence["wheel"] == wheel.name


@pytest.mark.parametrize(
    "payload",
    ["fly_ruler.data/scripts/fr-graph", "studio/main.py", "fly_ruler_ros2/__init__.py"],
)
def test_wheel_inspection_rejects_standalone_tool_binary(
    tmp_path: Path, payload: str
) -> None:
    wheel = write_wheel(
        tmp_path / f"fly_ruler-{VERSION}-cp312-cp312-manylinux_2_28_x86_64.whl",
        include_tool=payload,
    )
    with pytest.raises(RuntimeError, match="development/cache payloads"):
        inspect_wheel(wheel)


def write_sdist(
    path: Path,
    *,
    include_tool: str | None = None,
    omit_resource: str | None = None,
) -> Path:
    root = "fly_ruler-0.1.0/"
    files = (
        "build_backend.py",
        "python/fly_ruler_std/runtime/graph/_static/index.html",
        "python/fly_ruler_std/runtime/plot/_static/index.html",
        "LICENSE",
        "pyproject.toml",
        "rust/Cargo.toml",
        "rust/Cargo.lock",
        "rust/src/lib.rs",
        "python/fly_ruler_core/__init__.py",
        "python/fly_ruler_core/_core.pyi",
        "python/fly_ruler_core/py.typed",
        "python/fly_ruler_std/__init__.py",
        "python/fly_ruler_std/py.typed",
        "python/fly_ruler_docs/__init__.py",
        "python/fly_ruler_docs/cli.py",
        "python/fly_ruler_docs/server.py",
        "python/fly_ruler_docs/py.typed",
        "python/fly_ruler_docs/_static/index.html",
        "python/fly_ruler_core/codegen/resources.py",
        "python/fly_ruler_core/_numeric/jax.py",
    ) + tuple(f"python/{name}" for name in CODEGEN_TEMPLATES)
    with tarfile.open(path, "w:gz") as archive:
        for name in files:
            if name == omit_resource:
                continue
            entry = tarfile.TarInfo(root + name)
            entry.size = 1
            archive.addfile(entry, io.BytesIO(b"x"))
        if include_tool:
            entry = tarfile.TarInfo(root + include_tool)
            entry.size = 1
            archive.addfile(entry, io.BytesIO(b"x"))
    return path


@pytest.mark.parametrize(
    "payload", ["graph/README.md", "studio/main.py", "fly_ruler_ros2/__init__.py"]
)
def test_sdist_inspection_accepts_core_sources_and_rejects_tools(
    tmp_path: Path,
    payload: str,
) -> None:
    clean_sdist = write_sdist(tmp_path / "fly_ruler-0.1.0.tar.gz")
    evidence = inspect_sdist(clean_sdist)
    assert evidence["templates"] == len(CODEGEN_TEMPLATES)

    tool_sdist = write_sdist(
        tmp_path / "fly_ruler-with-tool-0.1.0.tar.gz", include_tool=payload
    )
    with pytest.raises(RuntimeError, match="excluded tools"):
        inspect_sdist(tool_sdist)


@pytest.mark.parametrize(
    "resource",
    [
        "fly_ruler_core/codegen/resources.py",
        "fly_ruler_core/_numeric/jax.py",
        "fly_ruler_core/codegen/python/templates/resource_cubic.jinja2",
        "fly_ruler_core/codegen/python/templates/casadi_block_functions.jinja2",
    ],
)
def test_wheel_inspection_requires_codegen_implementation(
    tmp_path: Path, resource: str
) -> None:
    wheel = write_wheel(tmp_path / "missing-cubic.whl", omit_resource=resource)
    with pytest.raises(RuntimeError, match="codegen implementation is missing"):
        inspect_wheel(wheel)


def test_wheel_inspection_rejects_a_version_different_from_the_manifest(
    tmp_path: Path,
) -> None:
    wheel = write_wheel(tmp_path / "wrong-version.whl", version="0.0.0")
    with pytest.raises(RuntimeError, match="unexpected distribution name or version"):
        inspect_wheel(wheel)


def test_wheel_rejects_wrong_template_name_even_with_the_same_count(
    tmp_path: Path,
) -> None:
    wheel = write_wheel(
        tmp_path / "wrong-template.whl",
        omit_resource="fly_ruler_core/codegen/casadi/templates/c_units/combined.c.jinja2",
        include_tool="fly_ruler_core/codegen/casadi/templates/c_units/wrong.c.jinja2",
    )
    with pytest.raises(RuntimeError, match="template inventory mismatch"):
        inspect_wheel(wheel)


def test_sdist_rejects_wrong_template_name_even_with_the_same_count(
    tmp_path: Path,
) -> None:
    sdist = write_sdist(
        tmp_path / "wrong-template.tar.gz",
        omit_resource="python/fly_ruler_core/codegen/casadi/templates/c_units/combined.c.jinja2",
        include_tool="python/fly_ruler_core/codegen/casadi/templates/c_units/wrong.c.jinja2",
    )
    with pytest.raises(RuntimeError, match="template inventory mismatch"):
        inspect_sdist(sdist)


def test_sdist_inspection_requires_casadi_block_template(tmp_path: Path) -> None:
    sdist = write_sdist(
        tmp_path / "missing-template.tar.gz",
        omit_resource=(
            "python/fly_ruler_core/codegen/python/templates/"
            "casadi_block_functions.jinja2"
        ),
    )
    with pytest.raises(RuntimeError, match="missing core source files"):
        inspect_sdist(sdist)


@pytest.mark.parametrize(
    "resource",
    [
        "fly_ruler_std/runtime/graph/_static/index.html",
        "fly_ruler_std/runtime/graph/_static/assets/main.js",
    ],
)
def test_wheel_requires_graph_web_assets(tmp_path: Path, resource: str) -> None:
    wheel = write_wheel(tmp_path / "missing-graph.whl", omit_resource=resource)
    with pytest.raises(RuntimeError, match="Graph web assets"):
        inspect_wheel(wheel)


def test_sdist_requires_graph_web_assets(tmp_path: Path) -> None:
    sdist = write_sdist(
        tmp_path / "missing-graph.tar.gz",
        omit_resource="python/fly_ruler_std/runtime/graph/_static/index.html",
    )
    with pytest.raises(RuntimeError, match="missing core source files"):
        inspect_sdist(sdist)


@pytest.mark.parametrize(
    "resource",
    [
        "fly_ruler_std/runtime/plot/_static/index.html",
        "fly_ruler_std/runtime/plot/_static/assets/main.js",
    ],
)
def test_wheel_requires_plot_web_assets(tmp_path: Path, resource: str) -> None:
    wheel = write_wheel(tmp_path / "missing-plot.whl", omit_resource=resource)
    with pytest.raises(RuntimeError, match="Plot web assets"):
        inspect_wheel(wheel)


def test_sdist_requires_plot_web_assets(tmp_path: Path) -> None:
    sdist = write_sdist(
        tmp_path / "missing-plot.tar.gz",
        omit_resource="python/fly_ruler_std/runtime/plot/_static/index.html",
    )
    with pytest.raises(RuntimeError, match="missing core source"):
        inspect_sdist(sdist)


@pytest.mark.parametrize(
    "resource",
    ["fly_ruler_docs/_static/index.html", "fly_ruler_docs/_static/assets/main.js"],
)
def test_wheel_requires_docs_web_assets(tmp_path: Path, resource: str) -> None:
    wheel = write_wheel(tmp_path / "missing-docs.whl", omit_resource=resource)
    with pytest.raises(RuntimeError, match="Docs web assets"):
        inspect_wheel(wheel)


def test_sdist_requires_docs_web_assets(tmp_path: Path) -> None:
    sdist = write_sdist(
        tmp_path / "missing-docs.tar.gz",
        omit_resource="python/fly_ruler_docs/_static/index.html",
    )
    with pytest.raises(RuntimeError, match="missing core source files"):
        inspect_sdist(sdist)


@pytest.mark.parametrize(
    "payload",
    ["examples/demo.py", "fly_ruler_docs/_static/examples/demo.py"],
)
def test_wheel_inspection_rejects_example_source_payloads(
    tmp_path: Path, payload: str
) -> None:
    wheel = write_wheel(tmp_path / "source.whl", include_tool=payload)
    with pytest.raises(RuntimeError, match="development/cache payloads"):
        inspect_wheel(wheel)


def test_wheel_inspection_accepts_built_documentation_examples(tmp_path: Path) -> None:
    wheel = write_wheel(
        tmp_path / "site.whl", include_tool="fly_ruler_docs/_static/examples/index.html"
    )
    assert inspect_wheel(wheel)["wheel"] == wheel.name
