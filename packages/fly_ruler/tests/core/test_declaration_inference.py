from __future__ import annotations

import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core.api._values import _as_signal, _normalize_dim


def test_shape_helpers_normalize_and_infer_literals() -> None:
    assert _normalize_dim(3) == (3,)
    assert _normalize_dim([2, 3]) == (2, 3)
    assert _as_signal(1.0).dim == [1]
    assert _as_signal([1.0, 2.0, 3.0]).dim == [3]
    assert _as_signal([[1.0, 2.0], [3.0, 4.0]]).dim == [2, 2]
    assert _as_signal(np.zeros((2, 3))).dim == [2, 3]
    assert _as_signal(True).dtype == "Bool"
    assert _as_signal([True, False]).dtype == "Bool"


def test_shape_helpers_reject_invalid_dimensions() -> None:
    with pytest.raises(TypeError, match="support only"):
        _normalize_dim((1, 2, 3))
    with pytest.raises(TypeError, match="non-negative"):
        _normalize_dim((-1,))
    with pytest.raises(TypeError, match="ragged"):
        _as_signal([[1.0], [2.0, 3.0]])


def test_output_infers_signal_and_expression_metadata() -> None:
    @fr.block
    def Gain():
        u = fr.input("u", (3,), unit="N", description="input vector")
        fr.output("passthrough", u)
        fr.output("shifted", u + 1.0)
        fr.output("forced", u, dim=(2,), dtype="Bool")

    @fr.system
    def Sys():
        Gain("gain")
        fr.export()

    schema = Sys.build("Root").ir._artifact_schema()
    outputs = schema["blocks"]["Root.gain"]["outputs"]

    assert outputs["passthrough"]["dim"] == [3]
    assert outputs["passthrough"]["dtype"] == "Float"
    assert outputs["shifted"]["dim"] == [3]
    assert outputs["forced"]["dim"] == [2]
    assert outputs["forced"]["dtype"] == "Bool"


def test_math_shape_ops_use_same_dimension_normalization() -> None:
    @fr.block
    def ShapeOps():
        z = fr.math.zeros([2, 3])
        o = fr.math.ones(2)
        r = fr.math.reshape(z, (3, 2))
        fr.output("z", z)
        fr.output("o", o)
        fr.output("r", r)

    @fr.system
    def Sys():
        ShapeOps("shape")
        fr.export()

    outputs = Sys.build("Root").ir._artifact_schema()["blocks"]["Root.shape"]["outputs"]
    assert outputs["z"]["dim"] == [2, 3]
    assert outputs["o"]["dim"] == [2]
    assert outputs["r"]["dim"] == [3, 2]


def test_output_infers_constant_metadata() -> None:
    @fr.block
    def Constants():
        fr.output("scalar", 1.0)
        fr.output("vector", [1.0, 2.0, 3.0])
        fr.output("matrix", np.eye(2))
        fr.output("flag", True)
        fr.output("flags", [True, False])

    @fr.system
    def Sys():
        Constants("constants")
        fr.export()

    outputs = Sys.build("Root").ir._artifact_schema()["blocks"]["Root.constants"][
        "outputs"
    ]

    assert outputs["scalar"]["dim"] == [1]
    assert outputs["vector"]["dim"] == [3]
    assert outputs["matrix"]["dim"] == [2, 2]
    assert outputs["flag"]["dtype"] == "Bool"
    assert outputs["flags"]["dim"] == [2]
    assert outputs["flags"]["dtype"] == "Bool"


def test_param_infers_dimension_from_default() -> None:
    @fr.block
    def Params():
        fr.param("scalar", default=2.0)
        fr.param("vector", default=[1.0, 2.0, 3.0])
        fr.param("matrix", default=np.eye(2))
        fr.param("explicit", dim=(4,))

    @fr.system
    def Sys():
        Params("params")
        fr.export()

    params = Sys.build("Root").ir._artifact_schema()["blocks"]["Root.params"]["params"]

    assert params["scalar"]["dim"] == [1]
    assert params["vector"]["dim"] == [3]
    assert params["matrix"]["dim"] == [2, 2]
    assert params["explicit"]["dim"] == [4]


def test_param_requires_dim_or_default() -> None:
    @fr.block
    def Bad():
        fr.param("missing")

    @fr.system
    def Sys():
        Bad("bad")
        fr.export()

    with pytest.raises(TypeError, match="requires either dim or default"):
        Sys.build("Root")


def test_ragged_sequence_inference_errors() -> None:
    @fr.block
    def Bad():
        fr.output("ragged", [[1.0], [2.0, 3.0]])

    @fr.system
    def Sys():
        Bad("bad")
        fr.export()

    with pytest.raises(TypeError, match="ragged"):
        Sys.build("Root")


@pytest.mark.parametrize(
    "dim", [True, False, 2.5, "3", [2.5], ["3"], [True], (1, False)]
)
def test_public_dimensions_reject_coercion_and_release_scope(dim) -> None:
    """错误维度不能静默改变模型形状，失败后仍能重新构建。"""

    @fr.block
    def Bad():
        fr.input("u", dim)

    @fr.system
    def BadSystem():
        Bad("bad")

    with pytest.raises(TypeError, match="int"):
        BadSystem.build("Bad")

    @fr.system
    def Healthy():
        fr.input("u", (2,))

    assert Healthy.build("Fresh").name == "Fresh"


@pytest.mark.parametrize("operation", [fr.math.zeros, fr.math.ones, fr.math.reshape])
@pytest.mark.parametrize("dim", [True, [1.9], ["2"], (False,)])
def test_math_shape_arguments_share_strict_integer_contract(operation, dim) -> None:
    if operation == fr.math.reshape:
        with pytest.raises(TypeError, match="int"):
            operation([1.0, 2.0], dim)
    else:
        with pytest.raises(TypeError, match="int"):
            operation(dim)


class _ShapeOnly:
    """有元数据但未实现数组转换契约的对象。"""

    shape = (2,)
    dtype = np.dtype("float64")


@pytest.mark.parametrize(
    "value",
    [
        object(),
        _ShapeOnly(),
        "3",
        ["1", "2"],
        1 + 2j,
        np.array([1.0], dtype=object),
        {"value": 1.0},
        np.ones((1, 1, 1)),
    ],
)
def test_output_rejects_unsupported_literals_instead_of_guessing_scalar(value) -> None:
    @fr.block
    def Bad():
        fr.output("value", value)

    @fr.system
    def System():
        Bad("bad")

    with pytest.raises(TypeError):
        System.build("Root")


@pytest.mark.parametrize(
    "value",
    [
        np.float64(2.5),
        np.bool_(True),
        np.array([[True], [False]]),
        np.arange(12.0).reshape(3, 4)[:, ::2],
        (1.0, 2.0),
    ],
)
def test_supported_numeric_literals_keep_values_shape_and_snapshot(value) -> None:
    import fly_ruler_core as core
    from fly_ruler_core import runtime, targets

    expected = np.asarray(value).copy()

    @fr.block
    def Constant():
        fr.output("value", value)

    @fr.system
    def System():
        block = Constant("constant")
        fr.export(value=block.value)

    program = core.compiler.prepare(System.build("Root"))
    if isinstance(value, np.ndarray):
        value[...] = 0
    model = runtime.bind(core.compiler.compile(program, target=targets.numpy))
    result = model.continuous_fn(
        0.0, model.x.build(), model.xd.build(), model.u.build(), model.p.default()
    )
    actual = model.y.read(result.y)["value"]
    np.testing.assert_array_equal(np.asarray(actual).reshape(-1), expected.reshape(-1))
    assert model.y.info("value").dim == (expected.shape or (1,))


@pytest.mark.parametrize("backend", ["jax", "casadi"])
def test_optional_numeric_array_providers_remain_accepted(backend) -> None:
    import fly_ruler_core as core
    from fly_ruler_core import runtime, targets

    if backend == "jax":
        jnp = pytest.importorskip("jax.numpy")
        value = jnp.array([[1.0, 2.0], [3.0, 4.0]])
    else:
        ca = pytest.importorskip("casadi")
        value = ca.DM([[1.0, 2.0], [3.0, 4.0]])

    @fr.block
    def Constant():
        fr.output("value", value)
        fr.param("gain", default=value)

    @fr.system
    def System():
        block = Constant("constant")
        fr.export(value=block.value)

    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(System.build("Root")), target=targets.numpy
        )
    )
    result = model.continuous_fn(
        0.0, model.x.build(), model.xd.build(), model.u.build(), model.p.default()
    )
    np.testing.assert_array_equal(
        np.asarray(result.y).reshape(-1), [1.0, 2.0, 3.0, 4.0]
    )
