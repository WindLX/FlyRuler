import numpy as np

from fr_evtol.config import eVTOLConfig, eVTOLPlantConstants


def test_default_config_has_consistent_inertia_and_control_limits() -> None:
    config = eVTOLConfig.default()

    assert config.constants.RPMMax is None
    inertia = np.asarray(config.constants.inertia)
    inertia_inv = np.asarray(config.constants.inertia_inv)
    np.testing.assert_allclose(inertia @ inertia_inv, np.eye(3), atol=1.0e-12)
    assert len(config.limits.lower) == 4
    assert len(config.limits.upper) == 4


def test_rpm_max_can_be_set_when_propulsion_data_is_available() -> None:
    constants = eVTOLPlantConstants(RPMMax=2400.0)

    assert constants.RPMMax == 2400.0
