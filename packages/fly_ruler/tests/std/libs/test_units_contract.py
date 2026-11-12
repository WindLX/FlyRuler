"""单位换算完整输入契约、全部公式与原生后端回归。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol, cast, overload

import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import compiler as compilation
from fly_ruler_core import runtime, targets
from fly_ruler_core.api.types import ModelDeclaration, Signal
from fly_ruler_core.model.numeric import RealSequence
from fly_ruler_core.runtime import NumpyArray
from fly_ruler_std.libs.units import (
    Angle,
    Force,
    Inertia,
    Length,
    Mass,
    Moment,
    Pressure,
    Speed,
    Temperature,
)

if TYPE_CHECKING:
    import casadi as ca
    import jax


class Conversion(Protocol):
    @overload
    def __call__(self, value: float, /) -> float: ...
    @overload
    def __call__(self, value: RealSequence, /) -> NumpyArray: ...
    @overload
    def __call__(self, value: NumpyArray, /) -> NumpyArray: ...
    @overload
    def __call__(self, value: Signal, /) -> Signal: ...
    @overload
    def __call__(self, value: ca.DM, /) -> ca.DM: ...
    @overload
    def __call__(self, value: ca.SX, /) -> ca.SX: ...
    @overload
    def __call__(self, value: ca.MX, /) -> ca.MX: ...
    @overload
    def __call__(self, value: jax.Array, /) -> jax.Array: ...


@dataclass(frozen=True)
class Case:
    convert: Conversion
    scale: float
    offset: float


CASES = [
    pytest.param(Case(Length.ft_to_m, Length.FT_TO_M, 0.0), id="Length.ft_to_m"),
    pytest.param(Case(Length.m_to_ft, 1.0 / Length.FT_TO_M, 0.0), id="Length.m_to_ft"),
    pytest.param(Case(Length.in_to_m, Length.IN_TO_M, 0.0), id="Length.in_to_m"),
    pytest.param(Case(Length.nmi_to_m, Length.NMI_TO_M, 0.0), id="Length.nmi_to_m"),
    pytest.param(
        Case(Length.m_to_nmi, 1.0 / Length.NMI_TO_M, 0.0), id="Length.m_to_nmi"
    ),
    pytest.param(Case(Speed.kts_to_mps, Speed.KTS_TO_MPS, 0.0), id="Speed.kts_to_mps"),
    pytest.param(
        Case(Speed.mps_to_kts, 1.0 / Speed.KTS_TO_MPS, 0.0), id="Speed.mps_to_kts"
    ),
    pytest.param(Case(Speed.fps_to_mps, Speed.FPS_TO_MPS, 0.0), id="Speed.fps_to_mps"),
    pytest.param(
        Case(Speed.mps_to_fps, 1.0 / Speed.FPS_TO_MPS, 0.0), id="Speed.mps_to_fps"
    ),
    pytest.param(Case(Speed.kmh_to_mps, Speed.KMH_TO_MPS, 0.0), id="Speed.kmh_to_mps"),
    pytest.param(Case(Mass.slug_to_kg, Mass.SLUG_TO_KG, 0.0), id="Mass.slug_to_kg"),
    pytest.param(
        Case(Mass.kg_to_slug, 1.0 / Mass.SLUG_TO_KG, 0.0), id="Mass.kg_to_slug"
    ),
    pytest.param(Case(Mass.lbm_to_kg, Mass.LB_TO_KG, 0.0), id="Mass.lbm_to_kg"),
    pytest.param(Case(Mass.kg_to_lbm, 1.0 / Mass.LB_TO_KG, 0.0), id="Mass.kg_to_lbm"),
    pytest.param(
        Case(Mass.weight_lbs_to_mass_slugs, 1.0 / 32.1740485564, 0.0),
        id="Mass.weight_lbs_to_mass_slugs",
    ),
    pytest.param(
        Case(Mass.weight_lbs_to_mass_kg, Mass.LB_TO_KG, 0.0),
        id="Mass.weight_lbs_to_mass_kg",
    ),
    pytest.param(Case(Force.lbf_to_n, Force.LBF_TO_N, 0.0), id="Force.lbf_to_n"),
    pytest.param(Case(Force.n_to_lbf, 1.0 / Force.LBF_TO_N, 0.0), id="Force.n_to_lbf"),
    pytest.param(
        Case(Moment.lbf_ft_to_nm, Moment.LBF_FT_TO_NM, 0.0), id="Moment.lbf_ft_to_nm"
    ),
    pytest.param(
        Case(Moment.nm_to_lbf_ft, 1.0 / Moment.LBF_FT_TO_NM, 0.0),
        id="Moment.nm_to_lbf_ft",
    ),
    pytest.param(
        Case(Inertia.slug_ft2_to_kg_m2, Inertia.SLUG_FT2_TO_KG_M2, 0.0),
        id="Inertia.slug_ft2_to_kg_m2",
    ),
    pytest.param(
        Case(Inertia.kg_m2_to_slug_ft2, 1.0 / Inertia.SLUG_FT2_TO_KG_M2, 0.0),
        id="Inertia.kg_m2_to_slug_ft2",
    ),
    pytest.param(
        Case(Pressure.psf_to_pa, Pressure.PSF_TO_PA, 0.0), id="Pressure.psf_to_pa"
    ),
    pytest.param(
        Case(Pressure.pa_to_psf, 1.0 / Pressure.PSF_TO_PA, 0.0), id="Pressure.pa_to_psf"
    ),
    pytest.param(
        Case(Pressure.inhg_to_pa, Pressure.INHG_TO_PA, 0.0), id="Pressure.inhg_to_pa"
    ),
    pytest.param(
        Case(Pressure.pa_to_inhg, 1.0 / Pressure.INHG_TO_PA, 0.0),
        id="Pressure.pa_to_inhg",
    ),
    pytest.param(
        Case(Pressure.psi_to_pa, Pressure.PSI_TO_PA, 0.0), id="Pressure.psi_to_pa"
    ),
    pytest.param(
        Case(Pressure.pa_to_psi, 1.0 / Pressure.PSI_TO_PA, 0.0), id="Pressure.pa_to_psi"
    ),
    pytest.param(
        Case(Pressure.atm_to_pa, Pressure.ATM_TO_PA, 0.0), id="Pressure.atm_to_pa"
    ),
    pytest.param(
        Case(Pressure.pa_to_atm, 1.0 / Pressure.ATM_TO_PA, 0.0), id="Pressure.pa_to_atm"
    ),
    pytest.param(
        Case(Temperature.celsius_to_kelvin, 1.0, 273.15),
        id="Temperature.celsius_to_kelvin",
    ),
    pytest.param(
        Case(Temperature.kelvin_to_celsius, 1.0, -273.15),
        id="Temperature.kelvin_to_celsius",
    ),
    pytest.param(
        Case(Temperature.fahrenheit_to_kelvin, 5.0 / 9.0, 273.15 - 32.0 * 5.0 / 9.0),
        id="Temperature.fahrenheit_to_kelvin",
    ),
    pytest.param(
        Case(Temperature.kelvin_to_fahrenheit, 1.8, 32.0 - 273.15 * 1.8),
        id="Temperature.kelvin_to_fahrenheit",
    ),
    pytest.param(
        Case(Temperature.rankine_to_kelvin, 5.0 / 9.0, 0.0),
        id="Temperature.rankine_to_kelvin",
    ),
    pytest.param(Case(Angle.deg_to_rad, Angle.DEG_TO_RAD, 0.0), id="Angle.deg_to_rad"),
    pytest.param(Case(Angle.rad_to_deg, Angle.RAD_TO_DEG, 0.0), id="Angle.rad_to_deg"),
]


@pytest.mark.parametrize("case", CASES)
def test_scalar_and_array_contract(case: Case) -> None:
    for value in (0, 1, -40, 123):
        actual = case.convert(value)
        assert type(actual) is float
        assert actual == pytest.approx(value * case.scale + case.offset, abs=1e-12)
    data = np.array([[-40.0, 0.0], [1.0, 123.0]])
    before = data.copy()
    data.flags.writeable = False
    actual_array = case.convert(data)
    assert type(actual_array) is np.ndarray
    assert actual_array.shape == data.shape
    np.testing.assert_allclose(
        actual_array, data * case.scale + case.offset, atol=1e-12
    )
    np.testing.assert_array_equal(data, before)
    # 0-D 数组仍是 0-D 数组或后端原生标量，不人为升成一维。
    scalar_array = np.array(123.0)
    assert np.shape(case.convert(scalar_array)) == ()


@pytest.mark.parametrize("case", CASES)
@pytest.mark.parametrize(
    "data", [[1, 2, 3], (1.0, 2.0, 3.0), range(1, 4), [[1, 2], [3, 4]], (), [[], []]]
)
def test_sequence_contract(case: Case, data: RealSequence) -> None:
    before = np.asarray(data, dtype=np.float64)
    actual = case.convert(data)
    assert type(actual) is np.ndarray
    assert actual.dtype == np.float64
    assert actual.shape == before.shape
    np.testing.assert_allclose(actual, before * case.scale + case.offset, atol=1e-12)
    np.testing.assert_array_equal(np.asarray(data), before)


@pytest.mark.parametrize("case", CASES)
@pytest.mark.parametrize(
    "data", ["12", b"12", ["1", "2"], [1, object()], [1 + 2j], [np.ones(2)]]
)
def test_invalid_sequences(case: Case, data: object) -> None:
    # 显式跨过静态类型入口，验证外部/动态输入在运行期失败。
    invalid = cast(RealSequence, data)
    with pytest.raises(TypeError):
        case.convert(invalid)


def test_native_numpy_dtype_promotion() -> None:
    floats = np.array([1, 2, 3], dtype=np.float32)
    integers = np.array([1, 2, 3], dtype=np.int64)
    # 四种算术及复合温度路径都保持原生精度，允许整数正常提升。
    floating_results = (
        Length.ft_to_m(floats),
        Length.m_to_ft(floats),
        Temperature.celsius_to_kelvin(floats),
        Temperature.kelvin_to_celsius(floats),
        Temperature.fahrenheit_to_kelvin(floats),
        Temperature.kelvin_to_fahrenheit(floats),
    )
    integer_results = (
        Length.ft_to_m(integers),
        Length.m_to_ft(integers),
        Temperature.celsius_to_kelvin(integers),
        Temperature.kelvin_to_celsius(integers),
        Temperature.fahrenheit_to_kelvin(integers),
        Temperature.kelvin_to_fahrenheit(integers),
    )
    for result in floating_results:
        assert result.dtype == np.float32
    for result in integer_results:
        assert result.dtype == np.float64
    np.testing.assert_allclose(floating_results[0], floats * Length.FT_TO_M)
    np.testing.assert_allclose(integer_results[0], integers * Length.FT_TO_M)


@pytest.mark.parametrize("case", CASES)
def test_signal_numpy_compilation(case: Case) -> None:
    @fr.block
    def Convert() -> None:
        value = fr.input("value", (3,))
        fr.output("converted", case.convert(value))

    @fr.system
    def System() -> None:
        value = fr.input("value", (3,))
        block = Convert("convert")
        value >> block.value
        fr.export(converted=block.converted)

    model_program = compilation.prepare(
        cast(ModelDeclaration, System.build("Root")),
    )
    model_target = compilation.compile(model_program, target=targets.numpy)
    model = runtime.bind(model_target)
    data = np.array([-40.0, 0.0, 123.0])
    _, _, output, _ = model.continuous_fn(
        0.0,
        model.x.build({}),
        model.xd.build({}),
        model.u.build({"Root::value": data}),
        model.p.build({}),
    )
    np.testing.assert_allclose(output, data * case.scale + case.offset, atol=1e-12)


@pytest.mark.parametrize("case", CASES)
def test_casadi_values_and_symbolic_jacobian(case: Case) -> None:
    ca = pytest.importorskip("casadi")
    data = np.array([-40.0, 0.0, 123.0])
    dm = case.convert(ca.DM(data))
    assert isinstance(dm, ca.DM)
    np.testing.assert_allclose(
        np.asarray(dm).ravel(), data * case.scale + case.offset, atol=1e-12
    )
    for kind in (ca.SX, ca.MX):
        x = kind.sym("x", 3)
        output = case.convert(x)
        assert isinstance(output, kind)
        evaluate = ca.Function("convert", [x], [output, ca.jacobian(output, x)])
        value, derivative = evaluate(data)
        np.testing.assert_allclose(
            np.asarray(value).ravel(), data * case.scale + case.offset, atol=1e-12
        )
        np.testing.assert_allclose(np.asarray(derivative), np.eye(3) * case.scale)


@pytest.mark.parametrize("case", CASES)
def test_jax_jit_and_differentiation(case: Case) -> None:
    jax = pytest.importorskip("jax")
    jnp = pytest.importorskip("jax.numpy")
    data = jnp.array([-40.0, 0.0, 123.0])
    output = jax.jit(case.convert)(data)
    assert isinstance(output, jax.Array)
    assert output.device == data.device
    assert output.shape == data.shape
    np.testing.assert_allclose(
        output, data * case.scale + case.offset, atol=5e-5, rtol=1e-6
    )
    np.testing.assert_allclose(
        jax.jacfwd(case.convert)(data), np.eye(3) * case.scale, rtol=1e-6
    )
    gradient = jax.grad(lambda x: jnp.sum(case.convert(x)))(data)
    np.testing.assert_allclose(gradient, np.full(3, case.scale), rtol=1e-6)


def test_reject_sequence_containing_signal() -> None:
    with pytest.raises(TypeError, match="expected real numbers"):
        Length.ft_to_m(cast(RealSequence, [fr.math.scalar(1.0)]))


def test_ragged_sequence_is_rejected() -> None:
    with pytest.raises(ValueError):
        Length.ft_to_m([[1, 2], [3]])


def test_native_numpy_scalar_types() -> None:
    value = np.float64(10.0)
    assert isinstance(Length.ft_to_m(value), np.float64)
    assert isinstance(Length.m_to_ft(value), np.float64)
    assert isinstance(Temperature.celsius_to_kelvin(value), np.float64)
    assert isinstance(Temperature.kelvin_to_celsius(value), np.float64)


def test_temperature_reference_points() -> None:
    np.testing.assert_allclose(
        Temperature.fahrenheit_to_kelvin([32, 212]), [273.15, 373.15]
    )
    np.testing.assert_allclose(
        Temperature.kelvin_to_fahrenheit([273.15, 373.15]), [32, 212]
    )
    np.testing.assert_allclose(Temperature.rankine_to_kelvin([0, 491.67]), [0, 273.15])
