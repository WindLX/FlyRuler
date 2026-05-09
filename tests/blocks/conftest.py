"""Shared fixtures for blocks tests."""

import pytest
from fly_ruler_core.core.types import SymbolGroup

from fly_ruler_std.backends import NumpyBackend

_empty: SymbolGroup = SymbolGroup({})


def _sg(**kwargs):
    """
    Create a SymbolGroup from keyword args (keys must be valid Python identifiers).
    """
    return SymbolGroup(kwargs)


@pytest.fixture
def system():
    """Create a simple test System."""
    from fly_ruler_core.core import System

    return System(NumpyBackend, name="test_system")


def _add_block(system, block_cls, name, config=None):
    """Add a block to the system and return it."""
    kwargs = {"name": name}
    if config is not None:
        kwargs["config"] = config
    return system.add_block(block_cls, **kwargs)


def _add_configless_block(system, block_cls, name):
    """Add a ConfiglessBlock (no config) directly."""
    blk = block_cls(backend=system.backend, name=name, parent=system)
    system._blocks[name] = blk
    return blk
