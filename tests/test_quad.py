"""Tests for the quadcopter model (Signal-first API)."""

from pathlib import Path

import fly_ruler_core as fr
import numpy as np
import pytest
import rtoml

from fr_quad.blocks import QuadRotorConfig
from fr_quad.system import QuadSystem, build_initial_state


@pytest.fixture
def rotor_config() -> QuadRotorConfig:
    return QuadRotorConfig()


def _compile(ir: fr.PyIrBuilder):
    return fr.Compiler(
        fr.CompilerSpec(backend="numpy", integrator="euler", dt=0.01)
    ).compile(ir)


def _resource_map(ir: fr.PyIrBuilder) -> dict:
    from fly_ruler_core.core.api.resource_namespace import _RESOURCE_REGISTRY

    return {
        p: _RESOURCE_REGISTRY[p] for p in ir.resource_paths if p in _RESOURCE_REGISTRY
    }


def _build_params_from_config(model: fr.CompiledModel) -> np.ndarray:
    config_path = Path(__file__).parent.parent / "config.toml"
    with open(config_path, encoding="utf-8") as fh:
        raw = rtoml.load(fh)
    uav = raw["uav_model"]
    inertia = np.array(uav["inertia"], dtype=np.float64).reshape(3, 3)
    inertia_inv = np.linalg.inv(inertia)
    p_map = {
        "mass": np.array([uav["mass"]]),
        "inertia": inertia,
        "inertia_inv": inertia_inv,
        "ref_lla": np.array([0.0, 0.0, 0.0]),
    }
    # Build with path-based keys — model.p.build ignores keys not present
    return model.p.build(
        {k: v for k, v in p_map.items() if any(k in pk for pk in model.p_keys)}
    )


class TestQuadCompilation:
    def test_compiles_with_numpy(self, rotor_config: QuadRotorConfig) -> None:
        ir = QuadSystem(rotor_config, name="quad")
        model = _compile(ir)

        assert model.module.n_x == 17
        assert model.module.n_u == 4
        assert model.module.n_y == 23

    def test_initial_state_shape(self, rotor_config: QuadRotorConfig) -> None:
        ir = QuadSystem(rotor_config, name="quad")
        model = _compile(ir)

        x0 = build_initial_state(model, rotor_config)
        assert x0.shape == (17,)


class TestQuadSimulation:
    def test_free_fall_step(self, rotor_config: QuadRotorConfig) -> None:
        ir = QuadSystem(rotor_config, name="quad")
        model = _compile(ir)
        resources = _resource_map(ir)

        x0 = build_initial_state(model, rotor_config)
        xd0 = model.xd.build()
        u0 = model.u.build({"motor_cmds": np.zeros(4)})
        p0 = model.p.build({})

        xs, ys, _effects = model.discrete_fn(
            0.0, x0, xd0, u0, p0, 1, resource_data=resources
        )
        y = model.get_y(ys[0])

        # pos_ned should be 3 components
        assert len(y["Root::pos_ned"]) == 3
        # With default mass=1, gravity should produce downward velocity
        assert y["Root::vel_ned"][2] < 0  # z positive down, free fall accelerates down
