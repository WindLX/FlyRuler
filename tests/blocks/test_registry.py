"""Tests for BlockRegistry and block imports."""

import pytest

from fly_ruler_std.blocks import std  # noqa: F401  # 触发所有 block 注册


class TestBlockRegistry:
    def test_get_block_class(self):
        from fly_ruler_std.blocks.registry import global_registry

        cls = global_registry.get_block_class("ConstantGravity")
        assert cls is not None

    def test_get_block_class_not_found(self):
        from fly_ruler_std.blocks.registry import global_registry

        with pytest.raises(KeyError):
            global_registry.get_block_class("NonExistentBlock")

    def test_get_categories(self):
        from fly_ruler_std.blocks.registry import global_registry

        categories = global_registry.get_categories()
        assert isinstance(categories, set)
        assert len(categories) > 0

    def test_get_catalog(self):
        from fly_ruler_std.blocks.registry import global_registry

        catalog = global_registry.get_catalog()
        assert isinstance(catalog, list)
        assert len(catalog) > 0
        for item in catalog:
            assert hasattr(item, "type_id")
            assert hasattr(item, "category")
            assert hasattr(item, "config_schema")

    def test_get_config_schema(self):
        from fly_ruler_std.blocks.registry import global_registry

        schema = global_registry.get_config_schema("Memory")
        assert isinstance(schema, dict)
        assert "properties" in schema


class TestBlockRegistryExtended:
    def test_all_registered_blocks_have_type_id(self):
        from fly_ruler_std.blocks.registry import global_registry

        catalog = global_registry.get_catalog()
        for item in catalog:
            assert item.type_id, f"Block {item} has no type_id"
            assert item.category, f"Block {item} has no category"

    def test_catalog_contains_all_expected_blocks(self):
        from fly_ruler_std.blocks.registry import global_registry

        catalog = global_registry.get_catalog()
        type_ids = {item.type_id for item in catalog}
        expected = [
            "ConstantGravity",
            "WGS84Gravity",
            "Memory",
            "Delay",
            "Mux",
            "Demux",
            "Selector",
            "RigidBody6DOF",
            "SimpleActuator",
            "StateSpace",
            "SteadyWind",
            "WindShear",
            "DrydenTurbulence",
        ]
        for name in expected:
            assert name in type_ids, f"Block {name} not in catalog"

    def test_catalog_items_have_config_schema(self):
        from fly_ruler_std.blocks.registry import global_registry

        catalog = global_registry.get_catalog()
        for item in catalog:
            assert isinstance(item.config_schema, dict)
            assert "type" in item.config_schema or "properties" in item.config_schema


class TestBlockImports:
    def test_import_registry(self):
        from fly_ruler_std.blocks.registry import global_registry, register

        assert global_registry is not None
        assert callable(register)

    def test_import_all_blocks(self):
        from fly_ruler_std.blocks.actuator.simple import SimpleActuator
        from fly_ruler_std.blocks.connection.demux import Demux
        from fly_ruler_std.blocks.connection.mux import Mux
        from fly_ruler_std.blocks.connection.selector import Selector
        from fly_ruler_std.blocks.continous.state_space import StateSpace
        from fly_ruler_std.blocks.discrete.delay import Delay
        from fly_ruler_std.blocks.discrete.memory import Memory
        from fly_ruler_std.blocks.physics.gravity import ConstantGravity, WGS84Gravity
        from fly_ruler_std.blocks.wind.dryden import DrydenTurbulence
        from fly_ruler_std.blocks.wind.steady import SteadyWind, WindShear

        assert ConstantGravity is not None
        assert WGS84Gravity is not None
        assert Memory is not None
        assert Delay is not None
        assert Mux is not None
        assert Demux is not None
        assert Selector is not None
        assert SimpleActuator is not None
        assert StateSpace is not None
        assert SteadyWind is not None
        assert WindShear is not None
        assert DrydenTurbulence is not None
