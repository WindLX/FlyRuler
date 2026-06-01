"""
Pytest configuration and fixtures for fly_ruler_core Python tests.

使用真实的类而非 Mock 进行测试。
"""

from typing import Any

import pytest
from fly_ruler_core._core import BlockId, PortId, PyTopology, SystemId
from fly_ruler_core.core.runtime.backend import MathBackend


class _TestBackend(MathBackend[Any]):
    """最小化的 MathBackend 具体子类，用于测试。"""

    pass


# 绕过 ABC 检查以允许实例化
_TestBackend.__abstractmethods__ = frozenset()


@pytest.fixture
def backend_cls() -> type[MathBackend[Any]]:
    """返回测试用 Backend 类。"""
    return _TestBackend


@pytest.fixture
def topology() -> PyTopology:
    """创建一个真实的 PyTopology 实例。"""
    return PyTopology()


@pytest.fixture
def system_id(topology: PyTopology) -> SystemId:
    """返回根系统的 SystemId。"""
    return topology.root


@pytest.fixture
def block_id(topology: PyTopology, system_id: SystemId) -> BlockId:
    """通过添加一个真实 Block 来获取 BlockId。"""
    return topology.add_block(system_id, "test_block")


@pytest.fixture
def port_id(topology: PyTopology, block_id: BlockId) -> PortId:
    """通过添加一个真实输入端口来获取 PortId。"""
    return topology.add_input(block_id, "test_port", [1], "Float", "", "")


@pytest.fixture
def sample_port_spec() -> Any:
    """Sample port spec for testing."""
    from fly_ruler_core.core.ir.metadata import InputSpec

    return InputSpec(
        name="test_input",
        dim=(1,),
        dtype="Float",
        description="Test input port",
        unit="",
    )
