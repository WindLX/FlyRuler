from __future__ import annotations

import ast
import sys
import tomllib
from pathlib import Path

from griffe import Alias, Attribute, Class, Function, Module, Object

REPO_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO_ROOT / "docs" / "src"))
from fly_ruler_docs.reference import packages as api_packages  # noqa: E402
from fly_ruler_docs.reference import public_surface  # noqa: E402

CATALOG = REPO_ROOT / "packages" / "fly_ruler" / "examples" / "catalog.toml"
PUBLIC_OPERATORS = {
    "__add__",
    "__radd__",
    "__sub__",
    "__rsub__",
    "__mul__",
    "__rmul__",
    "__truediv__",
    "__rtruediv__",
    "__matmul__",
    "__rmatmul__",
    "__pow__",
    "__rpow__",
    "__neg__",
    "__pos__",
    "__abs__",
    "__invert__",
    "__eq__",
    "__ne__",
    "__lt__",
    "__le__",
    "__gt__",
    "__ge__",
    "__getitem__",
    "__setitem__",
    "__delitem__",
    "__rshift__",
    "__lshift__",
    "__call__",
}


def _visible_paths() -> tuple[set[str], dict[str, Module]]:
    roots = api_packages.load_package_roots(("fly_ruler_core", "fly_ruler_std"))
    modules: dict[str, Module] = {}
    public_paths: set[str] = set()
    for package in ("fly_ruler_core", "fly_ruler_std"):
        found: dict[str, Module] = {}
        public_surface.collect_modules(roots[package], found)
        modules.update(found)
        documented = public_surface.documented_modules(roots[package], found)
        for module_path, module in documented.items():
            if public_surface.is_private(module_path):
                continue
            for name in public_surface.public_names(module):
                member = module.members[name]
                target = public_surface.resolved(member) or member
                if isinstance(target, Module):
                    continue
                if isinstance(target, Attribute) and "TypeVar(" in str(target.value):
                    continue
                qualified_name = f"{module_path}.{name}"
                public_paths.add(qualified_name)
                if isinstance(target, Class):
                    for child_name, child in target.members.items():
                        if (
                            child_name.startswith("_")
                            and child_name not in PUBLIC_OPERATORS
                        ):
                            continue
                        declaration = public_surface.resolved(child) or child
                        if not isinstance(declaration, (Function, Attribute, Class)):
                            continue
                        if target.module is None or declaration.module is None:
                            continue
                        if declaration.module.path != target.module.path:
                            continue
                        public_paths.add(f"{qualified_name}.{child_name}")

    for facade, module_name, class_name in (
        ("math", "math_namespace", "_MathNamespace"),
        ("resource", "resource_namespace", "_ResourceNamespace"),
    ):
        namespace = modules[f"fly_ruler_core.api.{module_name}"].members[class_name]
        if not isinstance(namespace, Class):
            raise AssertionError(f"expected class declaration for {class_name}")
        for child_name, child in namespace.members.items():
            if child_name.startswith("_"):
                continue
            declaration = public_surface.resolved(child) or child
            if isinstance(declaration, Function):
                public_paths.add(f"fly_ruler_core.{facade}.{child_name}")
    return public_paths, modules


def _resolve_path(path: str, modules: dict[str, Module]) -> Object | Module | None:
    segments = path.split(".")
    module_path = next(
        (
            ".".join(segments[:index])
            for index in range(len(segments), 0, -1)
            if ".".join(segments[:index]) in modules
        ),
        None,
    )
    if module_path is None:
        return None
    module = modules[module_path]
    remaining = segments[len(module_path.split(".")) :]
    if not remaining:
        return module
    current: Object | Module = module
    for segment in remaining:
        if isinstance(current, Alias):
            target = public_surface.resolved(current)
            if target is None:
                return None
            current = target
        if isinstance(current, (Module, Class)) and segment in current.members:
            current = current.members[segment]
            continue
        if isinstance(current, Attribute) and current.value is not None:
            namespace_name = str(current.value).removesuffix("()")
            namespace_modules = {
                "_MathNamespace": "fly_ruler_core.api.math_namespace",
                "_ResourceNamespace": "fly_ruler_core.api.resource_namespace",
            }
            module_path = namespace_modules.get(namespace_name)
            namespace = modules.get(module_path) if module_path is not None else None
            if namespace is not None and namespace_name in namespace.members:
                declaration = namespace.members[namespace_name]
                if isinstance(declaration, Class) and segment in declaration.members:
                    current = declaration.members[segment]
                    continue
        if isinstance(current, (Module, Class)):
            return None
        else:
            return None
    return current


def test_catalog_accounts_for_the_current_public_surface_and_candidates() -> None:
    catalog = tomllib.loads(CATALOG.read_text())
    covered = {path for topic in catalog["topic"] for path in topic["objects"]}
    candidates = {
        path for item in catalog["internal_candidate"] for path in item["objects"]
    }
    visible, modules = _visible_paths()

    assert not covered & candidates, (
        "internal candidates must not be marked as covered contracts"
    )
    assert covered | candidates == visible, (
        f"uncatalogued={sorted(visible - covered - candidates)}; "
        f"unknown_or_unsupported={sorted((covered | candidates) - visible)}"
    )
    assert all(
        _resolve_path(path, modules) is not None for path in covered | candidates
    )


def test_catalog_scenario_and_check_references_resolve() -> None:
    package = REPO_ROOT / "packages" / "fly_ruler"
    for topic in tomllib.loads(CATALOG.read_text())["topic"]:
        assert topic["scenarios"], topic["id"]
        assert topic["checks"], topic["id"]
        for reference in topic["scenarios"]:
            source, function = reference.split("::")
            path = package / "examples" / source
            declared = {
                node.name
                for node in ast.walk(ast.parse(path.read_text()))
                if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
            }
            assert function in declared, reference
        for reference in topic["checks"]:
            assert (package / reference).is_file(), reference


def test_std_catalog_uses_public_facades_without_internal_pages() -> None:
    roots = api_packages.load_package_roots(("fly_ruler_core", "fly_ruler_std"))
    found: dict[str, Module] = {}
    public_surface.collect_modules(roots["fly_ruler_std"], found)
    documented = public_surface.documented_modules(roots["fly_ruler_std"], found)
    expected_facades = {
        "fly_ruler_std.blocks.actuator",
        "fly_ruler_std.blocks.continous",
        "fly_ruler_std.blocks.discrete",
        "fly_ruler_std.blocks.physics",
        "fly_ruler_std.blocks.wind",
        "fly_ruler_std.libs.atmosphere",
        "fly_ruler_std.libs.coordinates",
        "fly_ruler_std.libs.linear_system",
        "fly_ruler_std.libs.rotation",
        "fly_ruler_std.libs.units",
        "fly_ruler_std.runtime.linearize",
        "fly_ruler_std.runtime.loop",
        "fly_ruler_std.runtime.record",
        "fly_ruler_std.runtime.trim",
    }
    internal_modules = {
        "fly_ruler_std.blocks.continous.derivative",
        "fly_ruler_std.blocks.physics.ground_contact",
        "fly_ruler_std.libs.linear_system.analysis",
        "fly_ruler_std.runtime.linearize.solver",
        "fly_ruler_std.runtime.loop.task",
        "fly_ruler_std.runtime.record.types",
        "fly_ruler_std.runtime.trim.spec",
    }

    assert expected_facades <= documented.keys()
    assert not internal_modules & documented.keys()

    std_paths = {
        path
        for topic in tomllib.loads(CATALOG.read_text())["topic"]
        for path in topic["objects"]
        if path.startswith("fly_ruler_std.")
    }
    assert not any(
        any(
            segment.startswith("_") and not segment.startswith("__")
            for segment in path.split(".")
        )
        for path in std_paths
    )
    rotation = found["fly_ruler_std.libs.rotation"]
    assert set(public_surface.public_names(rotation)) == {
        "Quaternion",
        "RotationMatrix",
    }
