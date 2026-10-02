from __future__ import annotations

import inspect

import fly_ruler_core as fr
import pytest
from fly_ruler_core import PyIrBuilder
from fly_ruler_core._core import _get_current_builder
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
        fr.Compiler().compile(captured_builders[0])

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
