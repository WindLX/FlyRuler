"""Tests for wind blocks: DrydenTurbulence, WindShear, SteadyWind."""

import numpy as np

from fly_ruler_std.backends import NumpyBackend

from .conftest import (
    _add_block,
    _empty,
    _sg,
)  # noqa: F401

# ============================================================================
# DrydenTurbulence — definition
# ============================================================================


class TestDrydenTurbulenceDefinition:
    def test_definition(self):
        from fly_ruler_std.blocks.wind.dryden import DrydenTurbulence

        definition = DrydenTurbulence.define(DrydenTurbulence.Config())
        assert "noise" in definition.inputs
        assert "airspeed" in definition.inputs
        assert "altitude" in definition.inputs
        assert "quat" in definition.inputs
        assert "wind_direction" in definition.inputs
        assert "turb_prob" in definition.inputs
        assert "gust_vel_body" in definition.outputs
        assert definition.inputs["noise"].dim == (4,)


# ============================================================================
# WindShear — definition + compute
# ============================================================================


class TestWindShearDefinition:
    def test_definition(self):
        from fly_ruler_std.blocks.wind.steady import WindShear

        definition = WindShear.define(WindShear.Config())
        assert "altitude" in definition.inputs
        assert "shear_factor" in definition.outputs
        assert "runway_altitude" in definition.params


class TestWindShearCompute:
    def test_shear_factor(self, system):
        from fly_ruler_std.blocks.wind.steady import WindShear

        shear = _add_block(system, WindShear, "shear", config=WindShear.Config())
        u = _sg(altitude=np.array([100.0]))
        p = _sg(runway_altitude=np.array([10.0]))
        out = shear.compute_input_dep_outputs(np.array(0.0), _empty, _empty, u, p)
        factor = NumpyBackend.asarray(out.shear_factor)
        assert factor.item() > 0.0


# ============================================================================
# SteadyWind — definition
# ============================================================================


class TestSteadyWindDefinition:
    def test_no_shear(self):
        from fly_ruler_std.blocks.wind.steady import SteadyWind, _SteadyWindConfig

        config = _SteadyWindConfig(enable_wind_shear=False)
        definition = SteadyWind.define(config)
        assert "quat" in definition.inputs
        assert "wind_speed" in definition.inputs
        assert "wind_direction" in definition.inputs
        assert "steady_wind" in definition.outputs
        assert definition.inputs["quat"].dim == (4,)

    def test_with_shear_has_extra_input(self):
        from fly_ruler_std.blocks.wind.steady import SteadyWind, _SteadyWindConfig

        config = _SteadyWindConfig(enable_wind_shear=True)
        definition = SteadyWind.define(config)
        assert "wind_shear_factor" in definition.inputs
