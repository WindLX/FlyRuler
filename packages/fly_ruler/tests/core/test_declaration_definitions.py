from __future__ import annotations

import inspect
import json

import fly_ruler_core as core
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import runtime
from fly_ruler_core._core import PyIrBuilder, _get_current_builder
from pydantic import BaseModel


class Options(BaseModel):
    gain: float = 1.0


def test_root_build_and_nested_declaration_calls() -> None:
    @fr.block
    def gain_block(gain: float = 2.0, *, enabled: bool = True) -> None:
        assert enabled

    @fr.system
    def plant(scale: float = 3.0, *, label: str = "plant") -> None:
        assert label == "plant"
        gain_block("gain", scale)

    builder = plant.build("aircraft", 4.0)
    assert builder.name == "aircraft"
    assert (
        str(inspect.signature(plant))
        == "(instance_name: str, /, scale: 'float' = 3.0, *, label: 'str' = 'plant')"
    )
    assert (
        str(inspect.signature(gain_block))
        == "(instance_name: str, /, gain: 'float' = 2.0, *, enabled: 'bool' = True)"
    )


def test_configured_declaration_requires_exact_first_annotation() -> None:
    @fr.block(config=Options)
    def configured(options: Options) -> None:
        del options

    assert configured.Config is Options

    @fr.system(config=Options)
    def configured_system(options: Options) -> None:
        del options

    assert configured_system.Config is Options

    @fr.block
    def unconfigured() -> None:
        pass

    assert "Config" not in vars(unconfigured)

    with pytest.raises(TypeError, match="annotated exactly"):

        @fr.block(config=Options)
        def wrong(options: BaseModel) -> None:
            del options


def test_caught_nested_failure_invalidates_root_and_releases_builder() -> None:
    captured_builders: list[PyIrBuilder] = []

    @fr.block
    def broken() -> None:
        raise KeyboardInterrupt("original")

    @fr.system
    def catches() -> None:
        captured_builders.append(_get_current_builder())
        try:
            broken("failed")
        except KeyboardInterrupt as exc:
            assert str(exc) == "original"

    with pytest.raises(ValueError, match="construction failed"):
        catches.build("failed-root")

    with pytest.raises(ValueError, match="cannot be compiled"):
        runtime.bind(core.compiler.compile(core.compiler.prepare(captured_builders[0])))

    @fr.system
    def healthy() -> None:
        pass

    assert healthy.build("healthy-root").name == "healthy-root"


def test_declaration_name_validation() -> None:
    @fr.system
    def empty() -> None:
        pass

    for invalid_name in ("", "bad.name", "bad::name"):
        with pytest.raises(ValueError):
            empty.build(invalid_name)


def test_duplicate_siblings_share_namespace_across_blocks_and_systems() -> None:
    @fr.block
    def unit() -> None:
        pass

    @fr.system
    def subsystem() -> None:
        pass

    @fr.system
    def parent() -> None:
        unit("same")
        subsystem("same")

    with pytest.raises(ValueError, match="already used"):
        parent.build("root")


def test_same_child_name_is_allowed_under_different_parents() -> None:
    @fr.block
    def unit() -> None:
        pass

    @fr.system
    def left() -> None:
        unit("child")

    @fr.system
    def right() -> None:
        unit("child")

    @fr.system
    def parent() -> None:
        left("left")
        right("right")

    assert parent.build("root").name == "root"


def test_build_and_nested_calls_enforce_active_scope() -> None:
    @fr.system
    def inner() -> None:
        pass

    @fr.block
    def unit() -> None:
        pass

    @fr.system
    def parent() -> None:
        with pytest.raises(RuntimeError, match="outside an active system"):
            inner.build("nested")

    with pytest.raises(ValueError, match="construction failed"):
        parent.build("root")
    assert inner.build("fresh").name == "fresh"
    with pytest.raises(ValueError, match="No active builder"):
        unit("orphan")
    with pytest.raises(ValueError, match="No active builder"):
        inner("orphan")


@pytest.mark.parametrize("failure", [RuntimeError, KeyboardInterrupt, SystemExit])
def test_all_base_exceptions_release_scope_and_allow_a_fresh_build(
    failure: type[BaseException],
) -> None:
    @fr.system
    def broken() -> None:
        raise failure("original")

    with pytest.raises(failure, match="original"):
        broken.build("broken")

    @fr.system
    def healthy() -> None:
        pass

    assert healthy.build("healthy").name == "healthy"


def test_configured_declarations_reject_missing_and_unresolved_annotations() -> None:
    with pytest.raises(TypeError, match="first parameter"):

        @fr.block(config=Options)
        def missing() -> None:
            pass

    with pytest.raises(TypeError, match="could not resolve"):

        def unresolved(options: Options) -> None:
            del options

        unresolved.__annotations__["options"] = "MissingOptions"
        fr.system(config=Options)(unresolved)


def test_callback_business_parameter_named_name_keeps_full_signature() -> None:
    @fr.system
    def named(name: str = "business", *, enabled: bool = True) -> None:
        assert name == "business"
        assert enabled

    assert str(inspect.signature(named)) == (
        "(instance_name: str, /, name: 'str' = 'business', *, enabled: 'bool' = True)"
    )
    assert named.build("root", enabled=True).name == "root"


def test_callback_business_parameter_named_instance_name_is_preserved() -> None:
    @fr.system
    def named(instance_name: str = "business") -> None:
        assert instance_name == "business"

    assert str(inspect.signature(named)) == (
        "(_instance_name: str, /, instance_name: 'str' = 'business')"
    )
    assert named.build("root").name == "root"


def test_failure_marker_is_private_to_the_python_api() -> None:
    builder = PyIrBuilder()
    assert hasattr(builder, "_mark_failed")
    assert not hasattr(builder, "mark_failed")


@pytest.mark.parametrize("attempt", ["block", "system", "build"])
def test_caught_scope_misuse_invalidates_the_root(attempt: str) -> None:
    @fr.block
    def child_block() -> None:
        pass

    @fr.system
    def child_system() -> None:
        pass

    @fr.block
    def parent() -> None:
        with pytest.raises(RuntimeError):
            if attempt == "block":
                child_block("child")
            elif attempt == "system":
                child_system("child")
            else:
                child_system.build("child")

    @fr.system
    def root() -> None:
        parent("parent")

    with pytest.raises(ValueError, match="construction failed"):
        root.build("root")

    @fr.system
    def fresh() -> None:
        pass

    assert fresh.build("fresh").name == "fresh"


def test_declaration_descriptions_preserve_docs_and_normalize_indentation() -> None:
    @fr.block
    def described_block() -> None:
        """块说明。

        保留第二段与换行。
            保留相对缩进。
        """

    @fr.system
    def child() -> None:
        """子系统说明。"""
        described_block("first")
        described_block("second")

    @fr.system
    def root() -> None:
        """根系统说明。"""
        child("child")

    assert described_block.__doc__ == described_block.fn.__doc__
    expected = "块说明。\n\n保留第二段与换行。\n    保留相对缩进。"
    assert described_block.description == expected
    assert root.description == "根系统说明。"
    assert child.description == "子系统说明。"
    builder = root.build("root")
    raw = json.loads(builder.to_json())
    assert raw["description"] == root.description
    assert raw["subsystems"]["child"]["description"] == child.description
    for block in raw["subsystems"]["child"]["blocks"].values():
        assert block["description"] == expected
    for include_exprs in (False, True):
        artifact = builder._artifact_schema(include_exprs=include_exprs)
        assert artifact["description"] == root.description
        subsystem = artifact["subsystems"][0]
        assert subsystem["description"] == child.description
        assert all(b["description"] == expected for b in subsystem["blocks"].values())


def test_configured_and_undocumented_declaration_descriptions() -> None:
    @fr.block(config=Options)
    def configured_block(options: Options) -> None:
        """带配置的块。"""
        del options

    @fr.block
    def undocumented_block() -> None:
        pass

    @fr.system
    def undocumented_system() -> None:
        undocumented_block("plain")

    @fr.system(config=Options)
    def configured_system(options: Options) -> None:
        """带配置的系统。"""
        configured_block("configured", options)
        undocumented_system("plain")

    builder = configured_system.build("root", Options())
    schema = builder._artifact_schema(include_exprs=False)
    assert configured_block.description == "带配置的块。"
    assert configured_system.description == schema["description"] == "带配置的系统。"
    assert schema["blocks"]["Root.configured"]["description"] == "带配置的块。"
    assert undocumented_block.description == undocumented_system.description == ""
    child = schema["subsystems"][0]
    assert child["description"] == ""
    assert child["blocks"]["Root.plain.plain"]["description"] == ""


def test_builder_scope_descriptions_default_to_empty() -> None:
    builder = PyIrBuilder()
    builder.begin_system("root")
    builder.begin_block("plain", "Plain")
    builder.end_block()
    builder.begin_subsystem("child")
    builder.end_subsystem()
    builder.end_system()
    schema = builder._artifact_schema(include_exprs=False)
    assert schema["description"] == ""
    assert schema["blocks"]["Root.plain"]["description"] == ""
    assert schema["subsystems"][0]["description"] == ""
