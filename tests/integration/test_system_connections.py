"""Integration tests for complex system-level connections.

These tests verify that the compiler correctly handles:
- Signal processing chains (mux / demux / selector)
- Nested subsystems
- Discrete-state blocks in loops
- Algebraic loop detection
- Multi-backend consistency
- Fan-out / deep chains / mixed discrete-continuous
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pytest
from fly_ruler_core import Compiler, CompilerSpec, System
from fly_ruler_core.core.block import ConfiglessBlock
from fly_ruler_core.core.interface import BlockConfig, BlockDefinition
from fly_ruler_core.core.types import SymbolGroup

from fly_ruler_std.backends import CasADiBackend, NumpyBackend
from fly_ruler_std.blocks.actuator import SimpleActuator
from fly_ruler_std.blocks.continous import StateSpace
from fly_ruler_std.blocks.discrete import Memory
from fly_ruler_std.integrator import RK4Integrator

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


class _PassthroughBlock(ConfiglessBlock[Any]):
    """A minimal input-dependent passthrough block for algebraic-loop tests."""

    @classmethod
    def define(cls, config: BlockConfig) -> BlockDefinition:
        return (
            BlockDefinition()
            .declare_input("in", dim=(1,))
            .declare_output("out", dim=(1,), source="input")
        )

    def compute_input_dep_outputs(
        self,
        t: Any,
        x: SymbolGroup[Any],
        xd: SymbolGroup[Any],
        u: SymbolGroup[Any],
        p: SymbolGroup[Any],
    ) -> SymbolGroup[Any]:
        return SymbolGroup(out=u["in"])


def _compile(system: System):
    """Compile a system with RK4 and dt=0.01."""
    spec = CompilerSpec(integrator_cls=RK4Integrator, dt=0.01)
    return Compiler(spec).compile(system)


# ===========================================================================
# 1. Fan-out: one output drives multiple inputs
# ===========================================================================


class TestFanOut:
    """A single block output connected to multiple downstream blocks."""

    @pytest.fixture
    def fanout_system(self):
        """Topology:
            ref -> ss1 -> [ss2, ss3] -> [out2, out3]
        ss1.y fans out to both ss2.u and ss3.u.
        """
        sys = System(NumpyBackend, name="fanout")

        ss1 = sys.add_block(
            StateSpace,
            name="ss1",
            config=StateSpace.Config(xdim=1, udim=1, ydim=1),
        )
        ss2 = sys.add_block(
            StateSpace,
            name="ss2",
            config=StateSpace.Config(xdim=1, udim=1, ydim=1),
        )
        ss3 = sys.add_block(
            StateSpace,
            name="ss3",
            config=StateSpace.Config(xdim=1, udim=1, ydim=1),
        )

        sys.wire(ss1.y >> ss2.u)
        sys.wire(ss1.y >> ss3.u)

        sys.add_input("ref", dim=ss1.u.dim)
        sys.wire(sys.ref >> ss1.u)
        sys.add_output("out2", dim=ss2.y.dim)
        sys.wire(ss2.y >> sys.out2)
        sys.add_output("out3", dim=ss3.y.dim)
        sys.wire(ss3.y >> sys.out3)

        return sys, ss1, ss2, ss3

    def test_compiles(self, fanout_system):
        sys, _ss1, _ss2, _ss3 = fanout_system
        compiled = _compile(sys)
        assert compiled.layout.dimensions.n_continuous_states == 3

    def test_both_branches_receive_same_signal(self, fanout_system):
        """Both downstream blocks should see the same ss1 output."""
        sys, ss1, ss2, ss3 = fanout_system
        compiled = _compile(sys)

        # All blocks are pure integrators
        p = compiled.build_p(
            {
                ss1.A.path: np.array([[0.0]]),
                ss1.B.path: np.array([[1.0]]),
                ss1.C.path: np.array([[1.0]]),
                ss1.D.path: np.array([[0.0]]),
                ss2.A.path: np.array([[0.0]]),
                ss2.B.path: np.array([[1.0]]),
                ss2.C.path: np.array([[1.0]]),
                ss2.D.path: np.array([[0.0]]),
                ss3.A.path: np.array([[0.0]]),
                ss3.B.path: np.array([[1.0]]),
                ss3.C.path: np.array([[1.0]]),
                ss3.D.path: np.array([[0.0]]),
            }
        )
        x0 = compiled.build_x(
            {
                ss1.x.path: np.array([2.0]),
                ss2.x.path: np.array([0.0]),
                ss3.x.path: np.array([0.0]),
            }
        )
        u0 = compiled.build_u({sys.ref.path: np.array([0.0])})

        x_next = compiled.discrete_fn(
            0.0, x0, np.zeros(compiled.layout.dimensions.n_discrete_states), u0, p
        )[0]
        # ss1: xdot = 0 -> x1 stays 2.0
        # ss2: xdot = ss1.y = 2.0 -> x2 = 0 + 0.01*2 = 0.02
        # ss3: xdot = ss1.y = 2.0 -> x3 = 0 + 0.01*2 = 0.02
        np.testing.assert_allclose(
            x_next,
            np.array([2.0, 0.02, 0.02]),
            rtol=1e-6,
        )


# ===========================================================================
# 2. Signal processing chain: Mux -> StateSpace -> Demux
# ===========================================================================


class TestSignalProcessingChain:
    """Anonymous blocks emulate Mux/Demux around a MIMO state-space plant."""

    @pytest.fixture
    def chain_system(self):
        """Topology:
        in0, in1  ->  mux_anon  ->  MIMO plant  ->  demux_anon  ->  out0, out1
        """
        sys = System(NumpyBackend, name="chain")

        sys.add_input("in0", dim=(1,))
        sys.add_input("in1", dim=(1,))

        # Mux: concatenate two 1-D signals into one 2-D signal
        _mux_out, mux = sys.add_anonymous_block(
            inputs={"in0": sys.in0, "in1": sys.in1},
            outputs={"out": {"dim": (2,), "dtype": "Float"}},
            compute=lambda t, u, _: {"out": NumpyBackend.concatenate([u.in0, u.in1])},
            name="mux",
        )

        plant = sys.add_block(
            StateSpace,
            name="plant",
            config=StateSpace.Config(xdim=2, udim=2, ydim=2),
        )

        sys.wire(mux.out >> plant.u)

        # Demux: slice 2-D signal into two 1-D signals
        _demux_out, demux = sys.add_anonymous_block(
            inputs={"in": plant.y},
            outputs={
                "out0": {"dim": (1,), "dtype": "Float"},
                "out1": {"dim": (1,), "dtype": "Float"},
            },
            compute=lambda t, u, _: {"out0": u["in"][0:1], "out1": u["in"][1:2]},
            name="demux",
        )

        sys.add_output("out0", dim=(1,))
        sys.wire(demux.out0 >> sys.out0)
        sys.add_output("out1", dim=(1,))
        sys.wire(demux.out1 >> sys.out1)

        return sys, mux, plant, demux

    def test_compiles(self, chain_system):
        sys, _mux, _plant, _demux = chain_system
        compiled = _compile(sys)
        assert compiled.layout.dimensions.n_inputs == 2
        assert compiled.layout.dimensions.n_outputs == 2

    def test_mimo_identity(self, chain_system):
        """With identity plant, output should equal state after one step."""
        sys, _mux, plant, _demux = chain_system
        compiled = _compile(sys)

        p = compiled.build_p(
            {
                plant.A.path: np.zeros((2, 2)),
                plant.B.path: np.eye(2),
                plant.C.path: np.eye(2),
                plant.D.path: np.zeros((2, 2)),
            }
        )
        x0 = compiled.build_x({plant.x.path: np.array([3.0, 5.0])})
        u0 = compiled.build_u(
            {
                sys.in0.path: np.array([0.0]),
                sys.in1.path: np.array([0.0]),
            }
        )

        x_next = compiled.discrete_fn(
            0.0, x0, np.zeros(compiled.layout.dimensions.n_discrete_states), u0, p
        )[0]
        # With zero input and A=0, x_next = x0 + dt * (B @ u) = x0
        np.testing.assert_allclose(x_next, x0, rtol=1e-12, atol=1e-12)


# ===========================================================================
# 3. Mixed source types: state-dep + input-dep blocks in series
# ===========================================================================


class TestMixedSourceSystem:
    """
    SimpleActuator (state-dep output) followed by an anonymous slice block (input-dep).
    """

    @pytest.fixture
    def mixed_system(self):
        """Topology:
        cmd  ->  actuator  ->  anon_slice  ->  selected_pos
        """
        sys = System(NumpyBackend, name="mixed")

        act = sys.add_block(
            SimpleActuator,
            name="act",
            config=SimpleActuator.Config(adim=2, is_trim=False),
        )

        # Anonymous block: pick the first channel (index 0) from a 2-D input
        _sel_out, sel = sys.add_anonymous_block(
            inputs={"in": act.position_out},
            outputs={"out": {"dim": (1,), "dtype": "Float"}},
            compute=lambda t, u, _: {"out": u["in"][0:1]},
            name="sel",
        )

        sys.add_input("cmd", dim=act.command.dim)
        sys.wire(sys.cmd >> act.command)
        sys.add_output("pos0", dim=(1,))
        sys.wire(sel.out >> sys.pos0)

        return sys, act, sel

    def test_compiles(self, mixed_system):
        sys, _act, _sel = mixed_system
        compiled = _compile(sys)
        assert compiled.layout.dimensions.n_continuous_states == 2

    def test_selector_sees_actuator_output(self, mixed_system):
        """The selector should correctly pick the first actuator channel."""
        sys, act, _sel = mixed_system
        compiled = _compile(sys)

        p = compiled.build_p(
            {
                act.gain.path: np.array([1.0, 2.0]),
                act.rate_limit.path: np.array([10.0, 10.0]),
                act.position_lower.path: np.array([-5.0, -5.0]),
                act.position_upper.path: np.array([5.0, 5.0]),
                act.initial_position.path: np.array([0.0, 0.0]),
            }
        )
        # state = [1.0, 3.0]
        x0 = compiled.build_x({act.position.path: np.array([1.0, 3.0])})
        u0 = compiled.build_u({sys.cmd.path: np.array([0.0, 0.0])})

        _, _, y, _ = compiled.continuous_fn(0.0, x0, np.zeros(0), u0, p)
        # selector picks index 0 -> 1.0
        assert y.shape == (1,)
        np.testing.assert_allclose(y, np.array([1.0]), rtol=1e-12)


# ===========================================================================
# 4. Nested subsystems
# ===========================================================================


class TestNestedSubsystems:
    """A subsystem containing blocks with internal wiring and exposed output."""

    @pytest.fixture
    def nested_system(self):
        """Topology:
            ref  ->  [inner: plant]  ->  out

        Inner exposes input and output; outer provides the reference source.
        """
        outer = System(NumpyBackend, name="outer")
        inner = outer.add_subsystem("inner")

        plant = inner.add_block(
            StateSpace,
            name="plant",
            config=StateSpace.Config(xdim=2, udim=1, ydim=1),
        )

        inner.add_input("u", dim=plant.u.dim)
        inner.wire(inner.u >> plant.u)
        inner.add_output("y", dim=plant.y.dim)
        inner.wire(plant.y >> inner.y)

        # Outer provides a reference source wired to inner input
        ref_src = outer.add_block(
            StateSpace,
            name="ref_src",
            config=StateSpace.Config(xdim=1, udim=1, ydim=1),
        )
        outer.wire(ref_src.y >> inner.u)
        outer.add_input("ref", dim=ref_src.u.dim)
        outer.wire(outer.ref >> ref_src.u)
        outer.add_output("out", dim=inner.y.dim)
        outer.wire(inner.y >> outer.out)

        return outer, inner, ref_src, plant

    def test_compiles(self, nested_system):
        outer, _inner, _ref_src, _plant = nested_system
        compiled = _compile(outer)
        assert compiled.layout.dimensions.n_continuous_states == 3

    def test_step_runs(self, nested_system):
        outer, _inner, ref_src, plant = nested_system
        compiled = _compile(outer)

        p = compiled.build_p(
            {
                ref_src.A.path: np.array([[0.0]]),
                ref_src.B.path: np.array([[0.0]]),
                ref_src.C.path: np.array([[0.0]]),
                ref_src.D.path: np.array([[1.0]]),
                plant.A.path: np.array([[0.0, 1.0], [-1.0, -0.5]]),
                plant.B.path: np.array([[0.0], [1.0]]),
                plant.C.path: np.array([[1.0, 0.0]]),
                plant.D.path: np.array([[0.0]]),
            }
        )
        x0 = compiled.build_x(
            {
                ref_src.x.path: np.array([0.0]),
                plant.x.path: np.array([0.0, 0.0]),
            }
        )
        u0 = compiled.build_u({outer.ref.path: np.array([1.0])})

        x_next = compiled.discrete_fn(
            0.0, x0, np.zeros(compiled.layout.dimensions.n_discrete_states), u0, p
        )[0]
        assert x_next.shape == (3,)
        assert np.isfinite(x_next).all()


# ===========================================================================
# 5. Discrete-state block in a loop
# ===========================================================================


class TestDiscreteStateFeedback:
    """Memory block used as a unit-delay in a feedback path."""

    @pytest.fixture
    def discrete_loop_system(self):
        """Topology:
            ref_src  ->  plant
            plant.y  ->  mem  ->  anon_passthrough  ->  out

        A passthrough ref_src provides the plant input so plant.u is driven.
        The memory delays plant output, which an anonymous block passes through.
        """
        sys = System(NumpyBackend, name="discrete_loop")

        ref_src = sys.add_block(
            StateSpace,
            name="ref_src",
            config=StateSpace.Config(xdim=1, udim=1, ydim=1),
        )
        plant = sys.add_block(
            StateSpace,
            name="plant",
            config=StateSpace.Config(xdim=1, udim=1, ydim=1),
        )
        mem = sys.add_block(
            Memory,
            name="mem",
            config=Memory.Config(shape=(1,)),
        )

        # Anonymous block: passthrough (identity) for a 1-D signal
        _sel_out, sel = sys.add_anonymous_block(
            inputs={"in": mem.output},
            outputs={"out": {"dim": (1,), "dtype": "Float"}},
            compute=lambda t, u, _: {"out": u["in"]},
            name="sel",
        )

        sys.wire(ref_src.y >> plant.u)
        sys.wire(plant.y >> mem.input)

        sys.add_input("ref", dim=ref_src.u.dim)
        sys.wire(sys.ref >> ref_src.u)
        sys.add_output("out", dim=(1,))
        sys.wire(sel.out >> sys.out)

        return sys, ref_src, plant, mem, sel

    def test_compiles(self, discrete_loop_system):
        sys, _ref_src, _plant, _mem, _sel = discrete_loop_system
        compiled = _compile(sys)
        assert compiled.layout.dimensions.n_discrete_states == 1

    def test_memory_delays_signal(self, discrete_loop_system):
        """The memory should delay the plant output by one step."""
        sys, ref_src, plant, mem, _sel = discrete_loop_system
        compiled = _compile(sys)

        # Integrator plant, passthrough ref_src
        p = compiled.build_p(
            {
                ref_src.A.path: np.array([[0.0]]),
                ref_src.B.path: np.array([[0.0]]),
                ref_src.C.path: np.array([[0.0]]),
                ref_src.D.path: np.array([[1.0]]),
                plant.A.path: np.array([[0.0]]),
                plant.B.path: np.array([[1.0]]),
                plant.C.path: np.array([[1.0]]),
                plant.D.path: np.array([[0.0]]),
            }
        )
        x0 = compiled.build_x(
            {
                ref_src.x.path: np.array([0.0]),
                plant.x.path: np.array([0.0]),
            }
        )
        xd0 = compiled.build_xd({mem.mem.path: np.array([5.0])})
        u0 = compiled.build_u({sys.ref.path: np.array([0.0])})

        # step 1: plant input = ref_src.y = 0, mem output = 5 -> sel output = 5
        x1, xd1, y1, _ = compiled.discrete_fn(0.0, x0, xd0, u0, p)
        # plant is integrator: x_next = x + dt * u = 0 + 0.01*0 = 0.0
        x1_group = compiled.get_x(x1)
        np.testing.assert_allclose(
            x1_group[plant.x.path],
            np.array([0.0]),
            rtol=1e-12,
        )
        # sel output = mem output = 5.0
        np.testing.assert_allclose(y1, np.array([5.0]), rtol=1e-12)
        # xd1 = plant output = 0.0 (before update)
        xd1_group = compiled.get_xd(xd1)
        np.testing.assert_allclose(
            xd1_group[mem.mem.path],
            np.array([0.0]),
            rtol=1e-12,
        )


# ===========================================================================
# 6. Algebraic loop detection
# ===========================================================================


class TestAlgebraicLoopDetection:
    """Two input-dep blocks wired in a cycle must raise an error."""

    def test_two_passthrough_in_cycle_raises(self):
        """Two _PassthroughBlock instances wired in a cycle should fail."""
        sys = System(NumpyBackend, name="algebraic")

        sel_a = sys.add_block(_PassthroughBlock, "sel_a")
        sel_b = sys.add_block(_PassthroughBlock, "sel_b")

        sys.wire(
            sel_a.out >> sel_b.inputs["in"],
            sel_b.out >> sel_a.inputs["in"],
        )

        spec = CompilerSpec(integrator_cls=RK4Integrator, dt=0.01)
        with pytest.raises(ValueError):
            Compiler(spec).compile(sys)

    def test_self_loop_raises(self):
        """A block feeding back into itself should fail."""
        sys = System(NumpyBackend, name="self_loop")

        sel = sys.add_block(_PassthroughBlock, "sel")

        sys.wire(sel.out >> sel.inputs["in"])

        spec = CompilerSpec(integrator_cls=RK4Integrator, dt=0.01)
        with pytest.raises(ValueError):
            Compiler(spec).compile(sys)


# ===========================================================================
# 7. Complex parameter routing
# ===========================================================================


class TestComplexParameterRouting:
    """Multiple blocks with independent parameters."""

    @pytest.fixture
    def multi_param_system(self):
        """Three independent StateSpace blocks, each with unique params."""
        sys = System(NumpyBackend, name="multi_param")

        ss1 = sys.add_block(
            StateSpace,
            name="ss1",
            config=StateSpace.Config(xdim=1, udim=1, ydim=1),
        )
        ss2 = sys.add_block(
            StateSpace,
            name="ss2",
            config=StateSpace.Config(xdim=1, udim=1, ydim=1),
        )
        ss3 = sys.add_block(
            StateSpace,
            name="ss3",
            config=StateSpace.Config(xdim=1, udim=1, ydim=1),
        )

        sys.wire(ss1.y >> ss2.u)
        sys.wire(ss2.y >> ss3.u)

        sys.add_input("in1", dim=ss1.u.dim)
        sys.wire(sys.in1 >> ss1.u)
        sys.add_output("out3", dim=ss3.y.dim)
        sys.wire(ss3.y >> sys.out3)

        return sys, ss1, ss2, ss3

    def test_all_params_are_independent(self, multi_param_system):
        sys, ss1, ss2, ss3 = multi_param_system
        compiled = _compile(sys)

        # Each block has A, B, C, D -> 12 scalar params total
        assert compiled.layout.dimensions.n_parameters == 12

        p = compiled.build_p(
            {
                ss1.A.path: np.array([[1.0]]),
                ss1.B.path: np.array([[0.0]]),
                ss1.C.path: np.array([[1.0]]),
                ss1.D.path: np.array([[0.0]]),
                ss2.A.path: np.array([[2.0]]),
                ss2.B.path: np.array([[0.0]]),
                ss2.C.path: np.array([[1.0]]),
                ss2.D.path: np.array([[0.0]]),
                ss3.A.path: np.array([[3.0]]),
                ss3.B.path: np.array([[0.0]]),
                ss3.C.path: np.array([[1.0]]),
                ss3.D.path: np.array([[0.0]]),
            }
        )
        assert p.shape == (12,)

    def test_step_with_unique_params(self, multi_param_system):
        sys, ss1, ss2, ss3 = multi_param_system
        compiled = _compile(sys)

        p = compiled.build_p(
            {
                ss1.A.path: np.array([[0.0]]),
                ss1.B.path: np.array([[1.0]]),
                ss1.C.path: np.array([[1.0]]),
                ss1.D.path: np.array([[0.0]]),
                ss2.A.path: np.array([[0.0]]),
                ss2.B.path: np.array([[1.0]]),
                ss2.C.path: np.array([[1.0]]),
                ss2.D.path: np.array([[0.0]]),
                ss3.A.path: np.array([[0.0]]),
                ss3.B.path: np.array([[1.0]]),
                ss3.C.path: np.array([[1.0]]),
                ss3.D.path: np.array([[0.0]]),
            }
        )
        x0 = compiled.build_x(
            {
                ss1.x.path: np.array([1.0]),
                ss2.x.path: np.array([2.0]),
                ss3.x.path: np.array([3.0]),
            }
        )
        u0 = compiled.build_u({sys.in1.path: np.array([0.5])})

        x_next = compiled.discrete_fn(
            0.0, x0, np.zeros(compiled.layout.dimensions.n_discrete_states), u0, p
        )[0]
        # All are integrators: xdot = u
        # ss1: xdot = 0.5 -> x1 = 1.0 + 0.01*0.5 = 1.005
        # ss2: xdot = ss1.y = 1.0 -> x2 = 2.0 + 0.01*1.0 = 2.01
        # ss3: xdot = ss2.y = 2.0 -> x3 = 3.0 + 0.01*2.0 = 3.02
        np.testing.assert_allclose(
            x_next,
            np.array([1.005, 2.01, 3.02]),
            rtol=1e-4,
        )


# ===========================================================================
# 8. Multi-backend consistency
# ===========================================================================


class TestMultiBackendConsistency:
    """Same topology compiled with NumpyBackend and CasADiBackend
    must produce numerically identical step results.
    """

    @pytest.fixture
    def topology(self):
        """Return a topology builder function."""

        def build(backend_cls):
            sys = System(backend_cls, name="consistency")

            ss = sys.add_block(
                StateSpace,
                name="ss",
                config=StateSpace.Config(xdim=2, udim=2, ydim=2),
            )

            sys.add_input("u", dim=ss.u.dim)
            sys.wire(sys.u >> ss.u)
            sys.add_output("y", dim=ss.y.dim)
            sys.wire(ss.y >> sys.y)
            return sys, ss

        return build

    def test_numpy_vs_casadi_step(self, topology):
        build = topology

        sys_np, ss_np = build(NumpyBackend)
        sys_ca, ss_ca = build(CasADiBackend)

        compiled_np = _compile(sys_np)
        compiled_ca = Compiler(
            CompilerSpec(integrator_cls=RK4Integrator, dt=0.01)
        ).compile(sys_ca)

        A = np.array([[0.0, 1.0], [-1.0, -0.2]])
        B = np.eye(2)
        C = np.eye(2)
        D = np.zeros((2, 2))

        p_np = compiled_np.build_p(
            {
                ss_np.A.path: A,
                ss_np.B.path: B,
                ss_np.C.path: C,
                ss_np.D.path: D,
            }
        )
        p_ca = compiled_ca.build_p(
            {
                ss_ca.A.path: A,
                ss_ca.B.path: B,
                ss_ca.C.path: C,
                ss_ca.D.path: D,
            }
        )

        x0_np = compiled_np.build_x({ss_np.x.path: np.array([1.0, 0.5])})
        u0_np = compiled_np.build_u({sys_np.u.path: np.array([0.1, -0.1])})
        xd0_np = np.zeros(compiled_np.layout.dimensions.n_discrete_states)

        x0_ca = compiled_ca.build_x({ss_ca.x.path: np.array([1.0, 0.5])})
        u0_ca = compiled_ca.build_u({sys_ca.u.path: np.array([0.1, -0.1])})
        xd0_ca = np.zeros(compiled_ca.layout.dimensions.n_discrete_states)

        x_np, _, _, _ = compiled_np.discrete_fn(0.0, x0_np, xd0_np, u0_np, p_np)
        x_ca, _, _, _ = compiled_ca.discrete_fn(0.0, x0_ca, xd0_ca, u0_ca, p_ca)

        np.testing.assert_allclose(
            x_np, CasADiBackend.to_numpy(x_ca), rtol=1e-12, atol=1e-12
        )
