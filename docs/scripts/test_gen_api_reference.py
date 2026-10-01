from __future__ import annotations

import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

import gen_api_reference as gen
from check_api_drift import compare_api_trees


def test_explicit_empty_all_exports_no_members() -> None:
    roots = gen.load_package_roots()
    found: dict[str, gen.Module] = {}
    gen.collect_modules(roots["fly_ruler_core"], found)
    module = found["fly_ruler_core.codegen.python"]

    assert module.exports == []
    assert gen.public_names(module) == []


def test_explicit_empty_all_module_has_no_api_page() -> None:
    roots = gen.load_package_roots()
    found: dict[str, gen.Module] = {}
    gen.collect_modules(roots["fly_ruler_core"], found)

    assert "fly_ruler_core.codegen.python" not in gen.documented_modules(
        roots["fly_ruler_core"], found
    )
    documented = gen.documented_modules(roots["fly_ruler_core"], found)
    assert "fly_ruler_core.codegen.python.templates" not in documented


def test_empty_all_does_not_hide_public_sibling_modules() -> None:
    roots = gen.load_package_roots()
    found: dict[str, gen.Module] = {}
    gen.collect_modules(roots["fly_ruler_std"], found)

    documented = gen.documented_modules(roots["fly_ruler_std"], found)
    assert "fly_ruler_std.blocks" in documented
    assert "fly_ruler_std.libs.rotation" in documented


def test_empty_all_does_not_hide_child_module() -> None:
    empty_parent = Mock(spec=gen.Module)
    empty_parent.exports = []
    public_child = Mock(spec=gen.Module)
    public_child.exports = None

    documented = gen.documented_modules(
        empty_parent,
        {"package": empty_parent, "package.child": public_child},
    )

    assert documented == {"package.child": public_child}


def test_api_drift_detects_changes_and_recovers() -> None:
    with TemporaryDirectory() as directory:
        root = Path(directory)
        expected = root / "expected"
        generated = root / "generated"
        expected.mkdir()
        generated.mkdir()
        expected_page = expected / "core" / "index.md"
        generated_page = generated / "core" / "index.md"
        expected_page.parent.mkdir()
        generated_page.parent.mkdir()
        expected_page.write_text("generated page\n")
        generated_page.write_text("generated page\n")

        assert compare_api_trees(expected, generated) == []
        expected_page.write_text("modified existing page\n")
        empty_extra_page = expected / "core" / "extra.md"
        empty_extra_page.write_bytes(b"")
        differences = compare_api_trees(expected, generated)
        assert "page contents differ: core/index.md" in differences
        assert "missing generated page: core/extra.md" in differences

        generated_extra_page = generated / "core" / "new_empty.md"
        generated_extra_page.write_bytes(b"")
        assert "unexpected generated page: core/new_empty.md" in compare_api_trees(
            expected, generated
        )

        expected_page.write_text("generated page\n")
        empty_extra_page.unlink()
        generated_extra_page.unlink()
        assert compare_api_trees(expected, generated) == []


def test_api_drift_preserves_the_manual_landing_page() -> None:
    with TemporaryDirectory() as directory:
        root = Path(directory)
        expected = root / "expected"
        generated = root / "generated"
        expected.mkdir()
        generated.mkdir()
        (expected / "index.md").write_text("manual navigation\n")
        assert compare_api_trees(
            expected, generated, manual_pages=frozenset({Path("index.md")})
        ) == []
        (expected / "unexpected.md").write_bytes(b"")
        assert compare_api_trees(
            expected, generated, manual_pages=frozenset({Path("index.md")})
        ) == ["missing generated page: unexpected.md"]
