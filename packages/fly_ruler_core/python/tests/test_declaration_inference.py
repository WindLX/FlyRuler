from __future__ import annotations

import fly_ruler_core as fr
import numpy as np
import pytest
from fly_ruler_core.api.shape import infer_dim, infer_dtype, normalize_dim


def test_shape_helpers_normalize_and_infer_literals() -> None:
    assert normalize_dim(3) == (3,)
    assert normalize_dim([2, 3]) == (2, 3)
    assert infer_dim(1.0) == (1,)
    assert infer_dim([1.0, 2.0, 3.0]) == (3,)
    assert infer_dim([[1.0, 2.0], [3.0, 4.0]]) == (2, 2)
    assert infer_dim(np.zeros((2, 3))) == (2, 3)
    assert infer_dtype(True) == "Bool"
    assert infer_dtype([True, False]) == "Bool"


def test_shape_helpers_reject_invalid_dimensions() -> None:
    with pytest.raises(TypeError, match="support only"):
        normalize_dim((1, 2, 3))
    with pytest.raises(TypeError, match="non-negative"):
        normalize_dim((-1,))
    with pytest.raises(TypeError, match="ragged"):
        infer_dim([[1.0], [2.0, 3.0]])


def test_output_infers_signal_and_expression_metadata() -> None:
    @fr.block
    def Gain():
        u = fr.input("u", (3,), unit="N", description="input vector")
        fr.output("passthrough", u)
        fr.output("shifted", u + 1.0)
        fr.output("forced", u, dim=(2,), dtype="Bool")

    @fr.system
    def Sys():
        Gain(name="gain")
        fr.export()

    schema = Sys(name="Root")._artifact_schema()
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
        ShapeOps(name="shape")
        fr.export()

    outputs = Sys(name="Root")._artifact_schema()["blocks"]["Root.shape"]["outputs"]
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
        Constants(name="constants")
        fr.export()

    outputs = Sys(name="Root")._artifact_schema()["blocks"]["Root.constants"]["outputs"]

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
        Params(name="params")
        fr.export()

    params = Sys(name="Root")._artifact_schema()["blocks"]["Root.params"]["params"]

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
        Bad(name="bad")
        fr.export()

    with pytest.raises(TypeError, match="requires either dim or default"):
        Sys(name="Root")


def test_ragged_sequence_inference_errors() -> None:
    @fr.block
    def Bad():
        fr.output("ragged", [[1.0], [2.0, 3.0]])

    @fr.system
    def Sys():
        Bad(name="bad")
        fr.export()

    with pytest.raises(TypeError, match="ragged"):
        Sys(name="Root")
