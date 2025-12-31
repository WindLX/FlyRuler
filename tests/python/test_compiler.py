"""Test the PyCompiler's ability to trace Python Block compute methods and generate IR."""

import fly_ruler_core as fr_core
from fly_ruler_core import (
    Block,
    BlockDefinition,
    InputSpec,
    OutputSpec,
    StateSpec,
    ParamSpec,
    SignalGroup,
    PySymbol,
    System,
)
import logging
import unittest

logging.basicConfig(level=logging.DEBUG)


class IntegratorBlock(Block):
    """Simple integrator: x_dot = u, y = x"""

    @classmethod
    def define(cls, config):
        return BlockDefinition(
            inputs={"u": InputSpec(name="u", dim=(1,))},
            outputs={"y": OutputSpec(name="y", dim=(1,))},
            states={"x": StateSpec(name="x", dim=(1,))},
        )

    def __init__(self, parent, name):
        super().__init__(name, parent, is_direct_feedthrough=False)

    def compute_outputs(
        self,
        t: PySymbol,
        x: SignalGroup,
        xd: SignalGroup,
        u: SignalGroup,
        p: SignalGroup,
    ) -> SignalGroup:
        # y = x
        return SignalGroup({"y": x.x})

    def compute_derivatives(
        self,
        t: PySymbol,
        x: SignalGroup,
        xd: SignalGroup,
        u: SignalGroup,
        p: SignalGroup,
    ) -> SignalGroup:
        # x_dot = u
        return SignalGroup({"x": u.u})


class GainBlock(Block):
    """Simple gain: y = K * u"""

    @classmethod
    def define(cls, config):
        return BlockDefinition(
            inputs={"u": InputSpec(name="u", dim=(1,))},
            outputs={"y": OutputSpec(name="y", dim=(1,))},
            params={"K": ParamSpec(name="K", dim=(1,), default=1.0)},
        )

    def __init__(self, parent, name):
        super().__init__(name, parent, is_direct_feedthrough=True)

    def compute_outputs(
        self,
        t: PySymbol,
        x: SignalGroup,
        xd: SignalGroup,
        u: SignalGroup,
        p: SignalGroup,
    ) -> SignalGroup:
        # y = K * u
        return SignalGroup({"y": p.K * u.u})


class TestCompiler(unittest.TestCase):
    def test_compiler_trace_single_block(self):
        """Test tracing a single block."""
        print("\n--- Test: Single Block Tracing ---")

        # Create a System (which holds the topology)
        system = System()  # Creates a root system with a new topology

        # Create an integrator block
        integrator = IntegratorBlock(system, "integrator1")

        # Create the compiler
        compiler = fr_core.PyCompiler(system.topology)

        # Register the block
        compiler.register_block(integrator.block_id, integrator)

        # Compile (this will trace the compute methods)
        compiler.compile()

        # Check IR summary
        summary = compiler.get_ir_summary()
        print(f"IR Summary: {summary}")

        self.assertGreater(summary["node_count"], 0)
        self.assertGreater(summary["sources"], 0)
        self.assertGreater(summary["sinks"], 0)

    def test_compiler_trace_connected_blocks(self):
        """Test tracing connected blocks."""
        print("\n--- Test: Connected Blocks Tracing ---")

        # Create a System
        system = System()

        # Create blocks
        integrator = IntegratorBlock(system, "integrator1")
        gain = GainBlock(system, "gain1")

        # Connect: integrator.y -> gain.u
        system.connect(integrator.y, gain.u)

        # Create the compiler
        compiler = fr_core.PyCompiler(system.topology)

        # Register blocks
        compiler.register_block(integrator.block_id, integrator)
        compiler.register_block(gain.block_id, gain)

        # Compile
        compiler.compile()

        # Check IR summary
        summary = compiler.get_ir_summary()
        print(f"IR Summary: {summary}")

        # Check execution order
        execution_order = compiler.get_execution_order()
        print(f"Execution Order: {execution_order}")

        self.assertEqual(len(execution_order), 2)
        self.assertGreater(summary["node_count"], 0)


if __name__ == "__main__":
    unittest.main()
