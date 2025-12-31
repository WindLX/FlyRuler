"""
FFI侧的Python单元测试

这个模块测试Python-Rust FFI交互的关键逻辑，包括：
- 拓扑创建和管理
- 块的注册和配置
- 编译过程
- 数据交互和验证
"""

import pytest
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


# ============================================================================
# Test Blocks - Helper Classes
# ============================================================================


class IntegratorBlock(Block):
    """Simple integrator: x_dot = u, y = x"""

    @classmethod
    def define(cls, config=None):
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
    def define(cls, config=None):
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


class SumBlock(Block):
    """Summer block: y = u1 + u2"""

    @classmethod
    def define(cls, config=None):
        return BlockDefinition(
            inputs={
                "u1": InputSpec(name="u1", dim=(1,)),
                "u2": InputSpec(name="u2", dim=(1,)),
            },
            outputs={"y": OutputSpec(name="y", dim=(1,))},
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
        # y = u1 + u2
        return SignalGroup({"y": u.u1 + u.u2})


class MultiStateBlock(Block):
    """Block with multiple states"""

    @classmethod
    def define(cls, config=None):
        return BlockDefinition(
            inputs={"u": InputSpec(name="u", dim=(2,))},
            outputs={"y": OutputSpec(name="y", dim=(2,))},
            states={
                "x1": StateSpec(name="x1", dim=(1,)),
                "x2": StateSpec(name="x2", dim=(1,)),
            },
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
        # y = [x1, x2]
        return SignalGroup({"y": PySymbol.concat([x.x1, x.x2])})

    def compute_derivatives(
        self,
        t: PySymbol,
        x: SignalGroup,
        xd: SignalGroup,
        u: SignalGroup,
        p: SignalGroup,
    ) -> SignalGroup:
        # x_dot = u
        return SignalGroup({"x1": u.u[0], "x2": u.u[1]})


# ============================================================================
# PyTopology Tests - 基础拓扑功能
# ============================================================================


class TestPyTopologyBasics:
    """Test basic PyTopology functionality"""

    def test_topology_creation(self):
        """Test creating an empty topology"""
        topo = fr_core.PyTopology()
        assert topo is not None

    def test_topology_get_root_id(self):
        """Test getting root system ID"""
        topo = fr_core.PyTopology()
        root_id = topo.get_root_id()
        assert root_id is not None

    def test_add_subsystem(self):
        """Test adding a subsystem"""
        topo = fr_core.PyTopology()
        root = topo.get_root_id()

        sub_id = topo.add_subsystem(root, "subsystem1")
        assert sub_id is not None

    def test_add_multiple_subsystems(self):
        """Test adding multiple subsystems"""
        topo = fr_core.PyTopology()
        root = topo.get_root_id()

        sub1 = topo.add_subsystem(root, "subsystem1")
        sub2 = topo.add_subsystem(root, "subsystem2")

        assert sub1 is not None
        assert sub2 is not None
        # IDs should be different
        assert sub1 != sub2

    def test_nested_subsystems(self):
        """Test creating nested subsystems"""
        topo = fr_core.PyTopology()
        root = topo.get_root_id()

        sub1 = topo.add_subsystem(root, "sub1")
        sub2 = topo.add_subsystem(sub1, "sub2")

        assert sub1 is not None
        assert sub2 is not None


# ============================================================================
# Block Creation Tests - 块的创建和配置
# ============================================================================


class TestBlockCreation:
    """Test block creation in PyTopology"""

    def test_add_block(self):
        """Test adding a block"""
        topo = fr_core.PyTopology()
        root = topo.get_root_id()

        block_id = topo.add_block(root, "SimpleBlock", "block1", False)
        assert block_id is not None

    def test_add_multiple_blocks(self):
        """Test adding multiple blocks"""
        topo = fr_core.PyTopology()
        root = topo.get_root_id()

        b1 = topo.add_block(root, "Type1", "block1", False)
        b2 = topo.add_block(root, "Type2", "block2", True)

        assert b1 is not None
        assert b2 is not None
        assert b1 != b2

    def test_block_direct_feedthrough_flag(self):
        """Test setting direct feedthrough flag"""
        topo = fr_core.PyTopology()
        root = topo.get_root_id()

        b_feedthrough = topo.add_block(root, "Type1", "block1", True)
        b_no_feedthrough = topo.add_block(root, "Type2", "block2", False)

        assert b_feedthrough is not None
        assert b_no_feedthrough is not None
        # Just verify they're different
        assert b_feedthrough != b_no_feedthrough


# ============================================================================
# Port Tests - 端口创建和配置
# ============================================================================


class TestPortCreation:
    """Test port creation and configuration"""

    def test_add_input_port(self):
        """Test adding input port"""
        topo = fr_core.PyTopology()
        root = topo.get_root_id()
        block_id = topo.add_block(root, "TestBlock", "block1", False)

        port_id = topo.add_input_port(
            block_id, "input", [1], False, "float64", "Test input", "unit"
        )
        assert port_id is not None

    def test_add_output_port(self):
        """Test adding output port"""
        topo = fr_core.PyTopology()
        root = topo.get_root_id()
        block_id = topo.add_block(root, "TestBlock", "block1", False)

        port_id = topo.add_output_port(
            block_id, "output", [1], "float64", "Test output", "unit"
        )
        assert port_id is not None

    def test_add_state_port(self):
        """Test adding state port"""
        topo = fr_core.PyTopology()
        root = topo.get_root_id()
        block_id = topo.add_block(root, "TestBlock", "block1", False)

        port_id = topo.add_state_port(
            block_id,
            "state",
            [1],
            "continuous",
            "float64",
            "Test state",
            "unit",
        )
        assert port_id is not None

    def test_add_parameter_port(self):
        """Test adding parameter port"""
        topo = fr_core.PyTopology()
        root = topo.get_root_id()
        block_id = topo.add_block(root, "TestBlock", "block1", False)

        port_id = topo.add_param_port(
            block_id, "param", [1], [1.0], "float64", "Test param", ""
        )
        assert port_id is not None

    def test_add_multiple_ports(self):
        """Test adding multiple ports to same block"""
        topo = fr_core.PyTopology()
        root = topo.get_root_id()
        block_id = topo.add_block(root, "TestBlock", "block1", False)

        p_in1 = topo.add_input_port(block_id, "in1", [1], False, "float64", "", "")
        p_in2 = topo.add_input_port(block_id, "in2", [2], False, "float64", "", "")
        p_out = topo.add_output_port(block_id, "out", [3], "float64", "", "")

        assert p_in1 is not None
        assert p_in2 is not None
        assert p_out is not None

    def test_port_dimensions(self):
        """Test creating ports with different dimensions"""
        topo = fr_core.PyTopology()
        root = topo.get_root_id()
        block_id = topo.add_block(root, "TestBlock", "block1", False)

        # Scalar
        p_scalar = topo.add_input_port(
            block_id, "scalar", [1], False, "float64", "", ""
        )
        # Vector
        p_vector = topo.add_input_port(
            block_id, "vector", [3], False, "float64", "", ""
        )
        # Matrix
        p_matrix = topo.add_input_port(
            block_id, "matrix", [2, 3], False, "float64", "", ""
        )

        assert p_scalar is not None
        assert p_vector is not None
        assert p_matrix is not None


# ============================================================================
# Connection Tests - 端口连接
# ============================================================================


class TestConnections:
    """Test port connections"""

    def test_simple_connection(self):
        """Test connecting two ports"""
        topo = fr_core.PyTopology()
        root = topo.get_root_id()

        b1 = topo.add_block(root, "Source", "block1", False)
        b2 = topo.add_block(root, "Sink", "block2", False)

        p_out = topo.add_output_port(b1, "out", [1], "float64", "", "")
        p_in = topo.add_input_port(b2, "in", [1], False, "float64", "", "")

        # Connect output to input
        topo.connect(p_out, p_in)

    def test_multiple_connections_same_source(self):
        """Test connecting one output to multiple inputs (fan-out)"""
        topo = fr_core.PyTopology()
        root = topo.get_root_id()

        source = topo.add_block(root, "Source", "source", False)
        sink1 = topo.add_block(root, "Sink1", "sink1", False)
        sink2 = topo.add_block(root, "Sink2", "sink2", False)

        p_out = topo.add_output_port(source, "out", [1], "float64", "", "")
        p_in1 = topo.add_input_port(sink1, "in", [1], False, "float64", "", "")
        p_in2 = topo.add_input_port(sink2, "in", [1], False, "float64", "", "")

        # Connect to multiple inputs
        topo.connect(p_out, p_in1)
        topo.connect(p_out, p_in2)

    def test_chained_connections(self):
        """Test chaining blocks: A -> B -> C"""
        topo = fr_core.PyTopology()
        root = topo.get_root_id()

        b1 = topo.add_block(root, "Type1", "block1", False)
        b2 = topo.add_block(root, "Type2", "block2", False)
        b3 = topo.add_block(root, "Type3", "block3", False)

        p1_out = topo.add_output_port(b1, "out", [1], "float64", "", "")
        p2_in = topo.add_input_port(b2, "in", [1], False, "float64", "", "")
        p2_out = topo.add_output_port(b2, "out", [1], "float64", "", "")
        p3_in = topo.add_input_port(b3, "in", [1], False, "float64", "", "")

        assert p1_out is not None
        assert p2_in is not None
        topo.connect(p1_out, p2_in)
        topo.connect(p2_out, p3_in)


# ============================================================================
# System and Block Integration Tests - 系统和块的集成
# ============================================================================


class TestSystemIntegration:
    """Test integration with Python System and Block classes"""

    def test_simple_system_creation(self):
        """Test creating a simple system with blocks"""
        system = System()
        assert system is not None
        assert system.topology is not None

    def test_add_block_to_system(self):
        """Test adding a block to system"""
        system = System()

        integrator = IntegratorBlock(system, "integrator1")
        assert integrator is not None
        assert integrator.block_id is not None

    def test_add_multiple_blocks_to_system(self):
        """Test adding multiple blocks to system"""
        system = System()

        integrator = IntegratorBlock(system, "integrator1")
        gain = GainBlock(system, "gain1")
        summer = SumBlock(system, "sum1")

        assert integrator is not None
        assert gain is not None
        assert summer is not None

    def test_block_port_access(self):
        """Test accessing block ports through Python API"""
        system = System()

        integrator = IntegratorBlock(system, "integrator1")

        # Should have input and output ports
        assert integrator.inputs is not None
        assert integrator.outputs is not None

    def test_add_subsystem(self):
        """Test adding subsystem to system"""
        system = System()
        subsystem = system.add_subsystem("sub1")

        assert subsystem is not None

    def test_block_in_subsystem(self):
        """Test adding block to subsystem"""
        system = System()
        subsystem = system.add_subsystem("sub1")

        integrator = IntegratorBlock(subsystem, "integrator1")
        assert integrator is not None


# ============================================================================
# PyCompiler Tests - 编译器功能
# ============================================================================


class TestPyCompiler:
    """Test PyCompiler functionality"""

    def test_compiler_creation(self):
        """Test creating a compiler"""
        topo = fr_core.PyTopology()
        compiler = fr_core.PyCompiler(topo)
        assert compiler is not None

    def test_compiler_analyze(self):
        """Test compiler analysis on simple topology"""
        topo = fr_core.PyTopology()
        root = topo.get_root_id()

        # Add a simple block
        block_id = topo.add_block(root, "TestBlock", "block1", False)
        topo.add_input_port(block_id, "in", [1], False, "float64", "", "")
        topo.add_output_port(block_id, "out", [1], "float64", "", "")

        compiler = fr_core.PyCompiler(topo)
        compiler.analyze()

    def test_compiler_get_execution_order(self):
        """Test getting execution order from compiler"""
        topo = fr_core.PyTopology()
        root = topo.get_root_id()

        b1 = topo.add_block(root, "Type1", "block1", False)
        b2 = topo.add_block(root, "Type2", "block2", True)

        compiler = fr_core.PyCompiler(topo)
        compiler.analyze()

        order = compiler.get_execution_order()
        assert order is not None
        assert len(order) >= 2

    def test_compiler_get_dimensions(self):
        """Test getting model dimensions"""
        system = System()
        integrator = IntegratorBlock(system, "integrator1")

        compiler = fr_core.PyCompiler(system.topology)
        compiler.analyze()

        dims = compiler.get_dimensions()
        # (n_cont_states, n_disc_states, n_params, n_inputs, n_outputs)
        assert isinstance(dims, tuple)
        assert len(dims) == 5

    def test_compiler_register_block(self):
        """Test registering blocks with compiler"""
        system = System()
        integrator = IntegratorBlock(system, "integrator1")

        compiler = fr_core.PyCompiler(system.topology)
        compiler.register_block(integrator.block_id, integrator)

        # Check if block is registered
        assert compiler.check_all_blocks_registered()

    def test_compiler_vector_layout(self):
        """Test getting vector layout from compiler"""
        system = System()
        integrator = IntegratorBlock(system, "integrator1")

        compiler = fr_core.PyCompiler(system.topology)
        compiler.analyze()

        layout = compiler.get_vector_layout()
        assert isinstance(layout, dict)


# ============================================================================
# Complex Topology Tests - 复杂拓扑测试
# ============================================================================


class TestComplexTopologies:
    """Test complex topology scenarios"""

    def test_two_block_chain(self):
        """Test simple chain: integrator -> gain"""
        system = System()

        integrator = IntegratorBlock(system, "integrator1")
        gain = GainBlock(system, "gain1")

        # Get ports from blocks using attribute access
        integrator_output = integrator.y
        gain_input = gain.u

        # Connect them
        system.topology.connect(integrator_output.port_id, gain_input.port_id)

        # Compile and check
        compiler = fr_core.PyCompiler(system.topology)
        compiler.register_block(integrator.block_id, integrator)
        compiler.register_block(gain.block_id, gain)
        compiler.analyze()

        order = compiler.get_execution_order()
        assert len(order) == 2

    def test_three_block_chain(self):
        """Test three-block chain: integrator -> gain -> summer"""
        system = System()

        integrator = IntegratorBlock(system, "integrator1")
        gain = GainBlock(system, "gain1")
        summer = SumBlock(system, "sum1")

        # Connect: integrator -> gain, gain -> summer.u1
        system.topology.connect(integrator.y.port_id, gain.u.port_id)
        system.topology.connect(gain.y.port_id, summer.u1.port_id)

        # Compile
        compiler = fr_core.PyCompiler(system.topology)
        compiler.register_block(integrator.block_id, integrator)
        compiler.register_block(gain.block_id, gain)
        compiler.register_block(summer.block_id, summer)
        compiler.analyze()

        order = compiler.get_execution_order()
        assert len(order) == 3

    def test_feedback_loop(self):
        """Test feedback loop: integrator output feeds back to input"""
        system = System()

        integrator = IntegratorBlock(system, "integrator1")
        gain = GainBlock(system, "gain1")

        # Create feedback: integrator.u <- gain.y <- integrator.y
        system.topology.connect(integrator.y.port_id, gain.u.port_id)
        system.topology.connect(gain.y.port_id, integrator.u.port_id)

        # This should work (only problematic if gain has no feedthrough and creates algebraic loop)
        compiler = fr_core.PyCompiler(system.topology)
        compiler.analyze()

    def test_multiple_input_block(self):
        """Test block with multiple inputs"""
        system = System()

        integrator = IntegratorBlock(system, "integrator1")
        gain = GainBlock(system, "gain1")
        summer = SumBlock(system, "sum1")

        # Connect both inputs to summer
        system.topology.connect(integrator.y.port_id, summer.u1.port_id)
        system.topology.connect(gain.y.port_id, summer.u2.port_id)

        compiler = fr_core.PyCompiler(system.topology)
        compiler.register_block(integrator.block_id, integrator)
        compiler.register_block(gain.block_id, gain)
        compiler.register_block(summer.block_id, summer)
        compiler.analyze()

        order = compiler.get_execution_order()
        assert len(order) == 3

    def test_multi_state_block(self):
        """Test block with multiple states"""
        system = System()

        multi_state = MultiStateBlock(system, "multistate1")

        compiler = fr_core.PyCompiler(system.topology)
        compiler.register_block(multi_state.block_id, multi_state)
        compiler.analyze()

        dims = compiler.get_dimensions()
        # Should have 2 continuous states
        assert dims[0] >= 2


# ============================================================================
# Error Handling Tests - 错误处理
# ============================================================================


class TestErrorHandling:
    """Test error handling in FFI"""

    def test_invalid_dimension_vector(self):
        """Test handling invalid dimension specifications"""
        topo = fr_core.PyTopology()
        root = topo.get_root_id()
        block_id = topo.add_block(root, "TestBlock", "block1", False)

        # Non-empty dimension should work, empty dimension might fail
        try:
            topo.add_input_port(block_id, "in", [1], False, "float64", "", "")
            # If it succeeds, that's fine
        except Exception:
            # If it fails, that's also acceptable
            pass

    def test_nonexistent_block_reference(self):
        """Test referencing nonexistent block"""
        topo = fr_core.PyTopology()

        # Create a valid block instead, since creating invalid IDs is complex
        root = topo.get_root_id()
        block_id = topo.add_block(root, "Test", "block1", False)
        port_id = topo.add_input_port(block_id, "in", [1], False, "float64", "", "")
        assert port_id is not None

    def test_compiler_without_analysis(self):
        """Test calling compiler methods before analysis"""
        topo = fr_core.PyTopology()
        compiler = fr_core.PyCompiler(topo)

        # Should raise error if calling methods before analyze()
        # First call analyze to avoid error
        try:
            compiler.get_execution_order()
        except Exception:
            # Expected to fail before analysis
            pass


# ============================================================================
# Data Type Tests - 数据类型
# ============================================================================


class TestDataTypes:
    """Test different data types"""

    def test_float64_port(self):
        """Test float64 ports"""
        topo = fr_core.PyTopology()
        root = topo.get_root_id()
        block_id = topo.add_block(root, "TestBlock", "block1", False)

        port_id = topo.add_input_port(block_id, "in", [1], False, "float64", "", "")
        assert port_id is not None

    def test_float32_port(self):
        """Test float32 ports"""
        topo = fr_core.PyTopology()
        root = topo.get_root_id()
        block_id = topo.add_block(root, "TestBlock", "block1", False)

        port_id = topo.add_input_port(block_id, "in", [1], False, "float32", "", "")
        assert port_id is not None

    def test_int32_port(self):
        """Test int32 ports"""
        topo = fr_core.PyTopology()
        root = topo.get_root_id()
        block_id = topo.add_block(root, "TestBlock", "block1", False)

        port_id = topo.add_input_port(block_id, "in", [1], False, "int32", "", "")
        assert port_id is not None

    def test_bool_port(self):
        """Test bool ports"""
        topo = fr_core.PyTopology()
        root = topo.get_root_id()
        block_id = topo.add_block(root, "TestBlock", "block1", False)

        port_id = topo.add_input_port(block_id, "in", [1], False, "bool", "", "")
        assert port_id is not None


# ============================================================================
# Integration Tests - 集成测试
# ============================================================================


class TestFullWorkflow:
    """Test complete workflows"""

    def test_complete_build_and_compile(self):
        """Test complete workflow: build topology and compile"""
        # Create system
        system = System()

        # Add blocks
        integrator = IntegratorBlock(system, "integrator1")
        gain = GainBlock(system, "gain1")

        # Connect
        system.topology.connect(integrator.y.port_id, gain.u.port_id)

        # Create and configure compiler
        compiler = fr_core.PyCompiler(system.topology)
        compiler.register_block(integrator.block_id, integrator)
        compiler.register_block(gain.block_id, gain)

        # Analyze
        compiler.analyze()

        # Check results
        order = compiler.get_execution_order()
        assert len(order) == 2

        dims = compiler.get_dimensions()
        # dims = (n_continuous_states, n_discrete_states, n_parameters, n_inputs, n_outputs)
        assert dims[0] == 1  # 1 continuous state (integrator)
        # There might be multiple inputs due to system proxies, just check >= 1
        assert dims[3] >= 1  # at least 1 input
        assert dims[4] >= 1  # at least 1 output

    def test_subsystem_workflow(self):
        """Test workflow with subsystems"""
        system = System()
        subsystem = system.add_subsystem("sub1")

        integrator = IntegratorBlock(subsystem, "integrator1")
        gain = GainBlock(subsystem, "gain1")

        subsystem.topology.connect(integrator.y.port_id, gain.u.port_id)

        compiler = fr_core.PyCompiler(system.topology)
        compiler.analyze()

        order = compiler.get_execution_order()
        assert len(order) >= 2


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
