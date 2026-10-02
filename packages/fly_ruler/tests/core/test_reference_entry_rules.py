from __future__ import annotations

import sys
from pathlib import Path

from griffe import Module

DOCS_SOURCE = Path(__file__).resolve().parents[4] / "docs" / "src"
sys.path.insert(0, str(DOCS_SOURCE))

from fly_ruler_docs.reference.generate import render_page  # noqa: E402
from fly_ruler_docs.reference.packages import load_package_roots  # noqa: E402
from fly_ruler_docs.reference.public_surface import (  # noqa: E402
    collect_modules,
    documented_modules,
    page_path,
)


def test_core_reference_uses_entries_and_hides_internal_files() -> None:
    root = load_package_roots()["fly_ruler_core"]
    found: dict[str, Module] = {}
    collect_modules(root, found)
    entries = documented_modules(root, found)
    assert {
        "fly_ruler_core.api",
        "fly_ruler_core.compiler",
        "fly_ruler_core.artifacts",
        "fly_ruler_core.runtime",
        "fly_ruler_core.targets",
    } <= entries.keys()
    assert (
        not {
            "fly_ruler_core.integrator",
            "fly_ruler_core.integrator.tableau",
            "fly_ruler_core.compiler.compiler",
            "fly_ruler_core.compiler.model_loading",
            "fly_ruler_core.artifacts.io",
            "fly_ruler_core.artifacts.store",
            "fly_ruler_core.runtime.native",
            "fly_ruler_core.runtime.model",
            "fly_ruler_core.api.math_namespace",
        }
        & entries.keys()
    )


def test_namespace_methods_are_rendered_without_public_implementation_classes() -> None:
    root = load_package_roots()["fly_ruler_core"]
    found: dict[str, Module] = {}
    collect_modules(root, found)
    entries = documented_modules(root, found)
    pages = {path: page_path(module) for path, module in entries.items()}
    contents = render_page(entries["fly_ruler_core.api"], entries, pages)
    assert '<a id="math-sin"></a>' in contents
    assert '<a id="resource-interpolator"></a>' in contents
    assert "### `_MathNamespace`" not in contents
    assert "### `_ResourceNamespace`" not in contents
