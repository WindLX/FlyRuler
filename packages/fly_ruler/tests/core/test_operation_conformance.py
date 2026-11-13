"""End-to-end operation conformance for generated numerical backends.

These tests intentionally execute real Systems. Source spelling is an internal
detail: the assertions cover declaration-time metadata, flat layout size,
backend execution, and JAX JIT behavior instead of looking for function names
inside generated text.
"""

from __future__ import annotations

import json
import shutil
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal, cast

import casadi as ca
import fly_ruler_core as core
import jax
import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import runtime, targets
from fly_ruler_core._core import PySignal, registered_ops_json
from fly_ruler_core.codegen import BackendCapabilityError
from fly_ruler_core.codegen.options import CompileOptions
from fly_ruler_core.model.declaration import ModelDeclaration
from fly_ruler_core.targets import _BuiltinTarget

type BuiltinTarget = (
    _BuiltinTarget[Literal["numpy"]]
    | _BuiltinTarget[Literal["casadi"]]
    | _BuiltinTarget[Literal["jax"]]
)

Expression = Callable[[PySignal, PySignal], PySignal]
Reference = Callable[[np.ndarray, np.ndarray], np.ndarray]


@dataclass(frozen=True)
class OperationCase:
    name: str
    expression: Expression
    reference: Reference
    a: tuple[float, ...] = (0.2, 0.4, 0.6)
    b: tuple[float, ...] = (1.2, 1.4, 1.6)
    unsupported: frozenset[str] = frozenset()


UNARY_CASES = (
    OperationCase("neg", lambda a, _b: -a, lambda a, _b: -a),
    OperationCase("sin", lambda a, _b: fr.math.sin(a), lambda a, _b: np.sin(a)),
    OperationCase("cos", lambda a, _b: fr.math.cos(a), lambda a, _b: np.cos(a)),
    OperationCase("tan", lambda a, _b: fr.math.tan(a), lambda a, _b: np.tan(a)),
    OperationCase("asin", lambda a, _b: fr.math.asin(a), lambda a, _b: np.asin(a)),
    OperationCase("acos", lambda a, _b: fr.math.acos(a), lambda a, _b: np.acos(a)),
    OperationCase("atan", lambda a, _b: fr.math.atan(a), lambda a, _b: np.atan(a)),
    OperationCase("sinh", lambda a, _b: fr.math.sinh(a), lambda a, _b: np.sinh(a)),
    OperationCase("cosh", lambda a, _b: fr.math.cosh(a), lambda a, _b: np.cosh(a)),
    OperationCase("tanh", lambda a, _b: fr.math.tanh(a), lambda a, _b: np.tanh(a)),
    OperationCase("asinh", lambda a, _b: fr.math.asinh(a), lambda a, _b: np.asinh(a)),
    OperationCase(
        "acosh",
        lambda a, _b: fr.math.acosh(a),
        lambda a, _b: np.acosh(a),
        a=(1.2, 1.4, 1.6),
    ),
    OperationCase("atanh", lambda a, _b: fr.math.atanh(a), lambda a, _b: np.atanh(a)),
    OperationCase("exp", lambda a, _b: fr.math.exp(a), lambda a, _b: np.exp(a)),
    OperationCase("log", lambda a, _b: fr.math.log(a), lambda a, _b: np.log(a)),
    OperationCase("log10", lambda a, _b: fr.math.log10(a), lambda a, _b: np.log10(a)),
    OperationCase("sqrt", lambda a, _b: fr.math.sqrt(a), lambda a, _b: np.sqrt(a)),
    OperationCase("abs", lambda a, _b: fr.math.abs(a), lambda a, _b: np.abs(a)),
    OperationCase("sign", lambda a, _b: fr.math.sign(a), lambda a, _b: np.sign(a)),
    OperationCase("ceil", lambda a, _b: fr.math.ceil(a), lambda a, _b: np.ceil(a)),
    OperationCase("floor", lambda a, _b: fr.math.floor(a), lambda a, _b: np.floor(a)),
    OperationCase(
        "round",
        lambda a, _b: fr.math.round(a),
        lambda a, _b: np.round(a),
        unsupported=frozenset({"casadi"}),
    ),
    OperationCase(
        "radians", lambda a, _b: fr.math.radians(a), lambda a, _b: np.radians(a)
    ),
    OperationCase(
        "degrees", lambda a, _b: fr.math.degrees(a), lambda a, _b: np.degrees(a)
    ),
    OperationCase(
        "zeros_like",
        lambda a, _b: fr.math.zeros_like(a),
        lambda a, _b: np.zeros_like(a),
    ),
    OperationCase(
        "ones_like", lambda a, _b: fr.math.ones_like(a), lambda a, _b: np.ones_like(a)
    ),
    OperationCase(
        "smooth_abs",
        lambda a, _b: fr.math.smooth_abs(a, epsilon=0.1),
        lambda a, _b: np.sqrt(a * a + 0.01),
    ),
    OperationCase(
        "smooth_positive",
        lambda a, _b: fr.math.smooth_positive(a, epsilon=0.1),
        lambda a, _b: 0.5 * (a + np.sqrt(a * a + 0.01)),
        a=(-0.2, 0.0, 0.4),
    ),
)

BINARY_CASES = (
    OperationCase("add", lambda a, b: a + b, lambda a, b: a + b),
    OperationCase("sub", lambda a, b: a - b, lambda a, b: a - b),
    OperationCase("mul", lambda a, b: a * b, lambda a, b: a * b),
    OperationCase("truediv", lambda a, b: a / b, lambda a, b: a / b),
    OperationCase("pow", lambda a, b: a**b, lambda a, b: a**b),
    OperationCase(
        "power", lambda a, b: fr.math.power(a, b), lambda a, b: np.power(a, b)
    ),
    OperationCase("hadamard", lambda a, b: fr.math.hadamard(a, b), lambda a, b: a * b),
    OperationCase(
        "atan2", lambda a, b: fr.math.atan2(a, b), lambda a, b: np.arctan2(a, b)
    ),
    OperationCase("max", lambda a, b: fr.math.max(a, b), lambda a, b: np.maximum(a, b)),
    OperationCase("min", lambda a, b: fr.math.min(a, b), lambda a, b: np.minimum(a, b)),
    OperationCase(
        "regularized_divide",
        lambda a, b: fr.math.regularized_divide(a, b, epsilon=0.1),
        lambda a, b: a * b / (b * b + 0.01),
    ),
    OperationCase(
        "greater_than", lambda a, b: fr.math.greater_than(a, b), lambda a, b: a > b
    ),
    OperationCase(
        "less_than", lambda a, b: fr.math.less_than(a, b), lambda a, b: a < b
    ),
    OperationCase(
        "greater_equal", lambda a, b: fr.math.greater_equal(a, b), lambda a, b: a >= b
    ),
    OperationCase(
        "less_equal", lambda a, b: fr.math.less_equal(a, b), lambda a, b: a <= b
    ),
)


@fr.block
def PortableStructuralOperations() -> None:
    """Operations supported by all three symbolic/numerical backends."""
    vector = fr.input("vector", 3)
    positive = fr.math.greater_than(vector, 0.0)
    below_two = fr.math.less_than(vector, 2.0)
    column = fr.math.reshape(vector, (3, 1))
    singleton = fr.math.reshape(vector[0], (1,))
    expanded = fr.math.expand_dims(singleton, axis=0)
    squeezed = fr.math.squeeze(expanded, axis=0)
    second = fr.math.reshape(vector[1], (1,))
    fr.output("zeros", fr.math.zeros((2, 2)))
    fr.output("ones", fr.math.ones(3))
    fr.output("eye", fr.math.eye(2))
    fr.output("squeeze", fr.math.squeeze(column, axis=1))
    fr.output("unsqueeze", fr.math.unsqueeze(vector, axis=0))
    fr.output("expand_dims", fr.math.expand_dims(vector, axis=1))
    fr.output("shape_concatenate", fr.math.concatenate([squeezed, second]))
    fr.output("shape_stack", fr.math.stack([squeezed, second], axis=0))
    fr.output("clip", fr.math.clip(vector, -0.25, 1.25))
    fr.output("smooth_clip", fr.math.smooth_clip(vector, -0.25, 1.25, epsilon=0.1))
    fr.output("smooth_sqrt", fr.math.smooth_sqrt(vector, epsilon=0.1))
    fr.output("where", fr.math.where(positive, vector, -vector))
    fr.output("if_else", fr.math.if_else(positive, vector, -vector))
    fr.output("logic_and", fr.math.logic_and(positive, below_two))
    fr.output("logic_or", fr.math.logic_or(positive, below_two))
    fr.output("logic_not", fr.math.logic_not(positive))


@fr.system
def PortableStructuralSystem() -> None:
    vector = fr.input("vector", 3)
    operations = PortableStructuralOperations("operations")
    fr.connect(vector, operations.vector)
    fr.export(
        zeros=operations.zeros,
        ones=operations.ones,
        eye=operations.eye,
        squeeze=operations.squeeze,
        unsqueeze=operations.unsqueeze,
        expand_dims=operations.expand_dims,
        shape_concatenate=operations.shape_concatenate,
        shape_stack=operations.shape_stack,
        clip=operations.clip,
        smooth_clip=operations.smooth_clip,
        smooth_sqrt=operations.smooth_sqrt,
        where=operations.where,
        if_else=operations.if_else,
        logic_and=operations.logic_and,
        logic_or=operations.logic_or,
        logic_not=operations.logic_not,
    )


@fr.block
def FunctionalArrayOperations() -> None:
    """Functional array operations supported by NumPy and JAX only."""
    vector = fr.input("vector", 3)
    fr.output("argmax", fr.math.argmax(vector))
    fr.output("argmin", fr.math.argmin(vector))
    fr.output("update_at", fr.math.update_at(vector, 1, 9.0))
    fr.output("add_at", fr.math.add_at(vector, 1, 9.0))
    fr.output("stop_gradient", fr.math.stop_gradient(vector))
    fr.output("ste", fr.math.ste(vector + 1.0, vector))


@fr.system
def FunctionalArraySystem() -> None:
    vector = fr.input("vector", 3)
    operations = FunctionalArrayOperations("operations")
    fr.connect(vector, operations.vector)
    fr.export(
        argmax=operations.argmax,
        argmin=operations.argmin,
        update_at=operations.update_at,
        add_at=operations.add_at,
        stop_gradient=operations.stop_gradient,
        ste=operations.ste,
    )


@fr.block
def NativeMathOperations() -> None:
    """All CasADi-supported arithmetic and linear-algebra operation families."""
    matrix = fr.input("matrix", (3, 3))
    a = fr.input("a", 3)
    b = fr.input("b", 3)
    for case in UNARY_CASES + BINARY_CASES:
        if "casadi" not in case.unsupported:
            fr.output(f"elementwise_{case.name}", case.expression(a, b))
    fr.output("matmul", matrix @ a)
    fr.output("transpose", fr.math.transpose(matrix))
    fr.output("dot", fr.math.dot(a, b))
    fr.output("cross", fr.math.cross(a, b))
    fr.output("norm", fr.math.norm(a))
    fr.output("det", fr.math.det(matrix))
    fr.output("inv", fr.math.inv(matrix))
    fr.output("solve", fr.math.solve(matrix, a))
    fr.output("sum", fr.math.sum(matrix, axis=0))
    fr.output("mean", fr.math.mean(matrix, axis=1))
    fr.output("prod", fr.math.prod(a))
    fr.output("max_reduce", fr.math.max_reduce(a))
    fr.output("min_reduce", fr.math.min_reduce(a))
    fr.output("reshape", fr.math.reshape(a, (3, 1)))
    fr.output("flatten", fr.math.flatten(matrix))
    fr.output("concatenate", fr.math.concatenate([a, b]))
    fr.output("stack0", fr.math.stack([a, b], axis=0))
    fr.output("stack1", fr.math.stack([a, b], axis=1))
    split_head, split_tail = fr.math.split(a, [1])
    fr.output("split_head", split_head)
    fr.output("split_tail", split_tail)
    fr.output("getitem", matrix[1, 2])
    fr.output("row", matrix[1, :])
    fr.output("column", matrix[:, 1])
    fr.output("get_at", fr.math.get_at(a, 1))
    fr.output("polyval", fr.math.polyval(a, 0.5))


@fr.system
def NativeOperationSystem() -> None:
    matrix = fr.input("matrix", (3, 3))
    a = fr.input("a", 3)
    b = fr.input("b", 3)
    math_operations = NativeMathOperations("math")
    structural_operations = PortableStructuralOperations("structural")
    fr.connect(matrix, math_operations.matrix)
    fr.connect(a, math_operations.a)
    fr.connect(b, math_operations.b)
    fr.connect(a, structural_operations.vector)
    exports = {
        f"math_{case.name}": math_operations[f"elementwise_{case.name}"]
        for case in UNARY_CASES + BINARY_CASES
        if "casadi" not in case.unsupported
    }
    for name in (
        "matmul",
        "transpose",
        "dot",
        "cross",
        "norm",
        "det",
        "inv",
        "solve",
        "sum",
        "mean",
        "prod",
        "max_reduce",
        "min_reduce",
        "reshape",
        "flatten",
        "concatenate",
        "stack0",
        "stack1",
        "split_head",
        "split_tail",
        "getitem",
        "row",
        "column",
        "get_at",
        "polyval",
    ):
        exports[f"linalg_{name}"] = math_operations[name]
    for name in (
        "zeros",
        "ones",
        "eye",
        "squeeze",
        "unsqueeze",
        "expand_dims",
        "clip",
        "smooth_clip",
        "smooth_sqrt",
        "where",
        "if_else",
        "logic_and",
        "logic_or",
        "logic_not",
    ):
        exports[f"structural_{name}"] = structural_operations[name]
    fr.export(**exports)


def _operation_system(case: OperationCase) -> ModelDeclaration:
    @fr.block
    def Operation() -> None:
        a = fr.input("a", 3)
        b = fr.input("b", 3)
        fr.output("result", case.expression(a, b))

    @fr.system
    def System() -> None:
        a = fr.input("a", 3)
        b = fr.input("b", 3)
        operation = Operation("operation")
        fr.connect(a, operation.a)
        fr.connect(b, operation.b)
        fr.export(result=operation.result)

    return System.build("Root")


def _flat(value: object) -> np.ndarray:
    if isinstance(value, ca.DM | ca.SX):
        return np.asarray(ca.DM(value), dtype=np.float64).reshape(-1)
    return np.asarray(value).reshape(-1)


@pytest.mark.parametrize("case", UNARY_CASES + BINARY_CASES, ids=lambda case: case.name)
@pytest.mark.parametrize("backend_name", ("numpy", "casadi", "jax"))
def test_elementwise_operation_conformance(
    case: OperationCase, backend_name: str
) -> None:
    backend = {
        "numpy": targets.numpy,
        "casadi": targets.casadi,
        "jax": targets.jax,
    }[backend_name]
    if backend_name in case.unsupported:
        with pytest.raises(BackendCapabilityError) as error:
            runtime.bind(
                core.compiler.compile(
                    core.compiler.prepare(_operation_system(case)),
                    target=backend,
                )
            )
        assert error.value.operation == case.name
        assert error.value.path == "Root.operation::result"
        return

    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(_operation_system(case)),
            target=backend,
        )
    )
    a = np.asarray(case.a)
    b = np.asarray(case.b)
    u = model.u.build({"Root::a": a, "Root::b": b})
    actual = model.continuous_fn(
        0.0, model.x.build(), model.xd.build(), u, model.p.build()
    )[2]
    expected = np.asarray(case.reference(a, b)).reshape(-1)
    assert model.n_y == expected.size
    np.testing.assert_allclose(_flat(actual), expected, rtol=1e-12, atol=1e-12)

    if backend_name == "jax":
        jitted = jax.jit(model.continuous_fn)
        jit_actual = jitted(0.0, model.x.build(), model.xd.build(), u, model.p.build())[
            2
        ]
        np.testing.assert_allclose(_flat(jit_actual), expected, rtol=1e-12, atol=1e-12)


def test_structural_linalg_reduction_and_index_operations() -> None:
    @fr.block
    def Operations() -> None:
        matrix = fr.input("matrix", (3, 3))
        vector = fr.input("vector", 3)
        other = fr.input("other", 3)
        fr.output("matmul", matrix @ vector)
        fr.output("transpose", fr.math.transpose(matrix))
        fr.output("dot", fr.math.dot(vector, other))
        fr.output("cross", fr.math.cross(vector, other))
        fr.output("norm", fr.math.norm(vector))
        fr.output("smooth_norm", fr.math.smooth_norm(vector, epsilon=0.1))
        fr.output("det", fr.math.det(matrix))
        fr.output("inv", fr.math.inv(matrix))
        fr.output("solve", fr.math.solve(matrix, vector))
        fr.output("sum", fr.math.sum(matrix, axis=0))
        fr.output("mean", fr.math.mean(matrix, axis=1))
        fr.output("prod", fr.math.prod(vector))
        fr.output("max_reduce", fr.math.max_reduce(vector))
        fr.output("min_reduce", fr.math.min_reduce(vector))
        fr.output("reshape", fr.math.reshape(vector, (3, 1)))
        fr.output("flatten", fr.math.flatten(matrix))
        fr.output("concatenate", fr.math.concatenate([vector, other]))
        fr.output("stack0", fr.math.stack([vector, other], axis=0))
        fr.output("stack1", fr.math.stack([vector, other], axis=1))
        fr.output("getitem", matrix[1, 2])
        fr.output("row", matrix[1, :])
        fr.output("column", matrix[:, 1])
        fr.output("get_at", fr.math.get_at(vector, 1))
        fr.output("polyval", fr.math.polyval(vector, 0.5))

    @fr.system
    def System() -> None:
        matrix = fr.input("matrix", (3, 3))
        vector = fr.input("vector", 3)
        other = fr.input("other", 3)
        operations = Operations("operations")
        fr.connect(matrix, operations.matrix)
        fr.connect(vector, operations.vector)
        fr.connect(other, operations.other)
        fr.export(
            matmul=operations.matmul,
            transpose=operations.transpose,
            dot=operations.dot,
            cross=operations.cross,
            norm=operations.norm,
            smooth_norm=operations.smooth_norm,
            det=operations.det,
            inv=operations.inv,
            solve=operations.solve,
            sum=operations.sum,
            mean=operations.mean,
            prod=operations.prod,
            max_reduce=operations.max_reduce,
            min_reduce=operations.min_reduce,
            reshape=operations.reshape,
            flatten=operations.flatten,
            concatenate=operations.concatenate,
            stack0=operations.stack0,
            stack1=operations.stack1,
            getitem=operations.getitem,
            row=operations.row,
            column=operations.column,
            get_at=operations.get_at,
            polyval=operations.polyval,
        )

    matrix = np.array([[3.0, 0.2, 0.1], [0.1, 2.5, 0.3], [0.2, 0.1, 2.0]])
    vector = np.array([1.0, 2.0, 3.0])
    other = np.array([0.5, -1.0, 2.0])
    expected = {
        "matmul": matrix @ vector,
        "transpose": matrix.T,
        "dot": np.dot(vector, other),
        "cross": np.cross(vector, other),
        "norm": np.linalg.norm(vector),
        "smooth_norm": np.sqrt(np.sum(vector**2) + 0.01),
        "det": np.linalg.det(matrix),
        "inv": np.linalg.inv(matrix),
        "solve": np.linalg.solve(matrix, vector),
        "sum": np.sum(matrix, axis=0),
        "mean": np.mean(matrix, axis=1),
        "prod": np.prod(vector),
        "max_reduce": np.max(vector),
        "min_reduce": np.min(vector),
        "reshape": vector.reshape(3, 1),
        "flatten": matrix.flatten(),
        "concatenate": np.concatenate([vector, other]),
        "stack0": np.stack([vector, other], axis=0),
        "stack1": np.stack([vector, other], axis=1),
        "getitem": matrix[1, 2],
        "row": matrix[1, :],
        "column": matrix[:, 1],
        "get_at": vector[1],
        "polyval": np.polyval(vector, 0.5),
    }
    for backend in (targets.numpy, targets.casadi, targets.jax):
        model = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(System.build("Root")),
                target=backend,
            )
        )
        u = model.u.build(
            {"Root::matrix": matrix, "Root::vector": vector, "Root::other": other}
        )
        flat_y = model.continuous_fn(
            0.0, model.x.build(), model.xd.build(), u, model.p.build()
        )[2]
        result = model.y.read(flat_y)
        for name, reference in expected.items():
            np.testing.assert_allclose(
                _flat(result[name]),
                np.asarray(reference).reshape(-1),
                rtol=1e-11,
                atol=1e-12,
            )


def test_portable_structural_operations_execute_on_every_backend() -> None:
    vector = np.array([-0.5, 0.5, 2.5])
    epsilon = 0.1
    smooth_positive = 0.5 * (vector + np.sqrt(vector**2 + epsilon**2))
    expected = {
        "zeros": np.zeros((2, 2)),
        "ones": np.ones(3),
        "eye": np.eye(2),
        "squeeze": vector,
        "unsqueeze": vector[None, :],
        "expand_dims": vector[:, None],
        "shape_concatenate": vector[:2],
        "shape_stack": vector[:2, None],
        "clip": np.clip(vector, -0.25, 1.25),
        "smooth_clip": (
            -0.25
            + 0.5 * (vector + 0.25 + np.sqrt((vector + 0.25) ** 2 + epsilon**2))
            - 0.5 * (vector - 1.25 + np.sqrt((vector - 1.25) ** 2 + epsilon**2))
        ),
        "smooth_sqrt": np.sqrt(smooth_positive),
        "where": np.where(vector > 0.0, vector, -vector),
        "if_else": np.where(vector > 0.0, vector, -vector),
        "logic_and": np.logical_and(vector > 0.0, vector < 2.0),
        "logic_or": np.logical_or(vector > 0.0, vector < 2.0),
        "logic_not": np.logical_not(vector > 0.0),
    }
    for backend in (targets.numpy, targets.casadi, targets.jax):
        model = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(PortableStructuralSystem.build("Root")),
                target=backend,
            )
        )
        y = model.continuous_fn(
            0.0,
            model.x.build(),
            model.xd.build(),
            model.u.build({"Root::vector": vector}),
            model.p.build(),
        )[2]
        result = model.y.read(y)
        for name, reference in expected.items():
            np.testing.assert_allclose(
                _flat(result[name]),
                np.asarray(reference).reshape(-1),
                rtol=1e-11,
                atol=1e-12,
            )

        if backend.name == "jax":
            jitted = jax.jit(model.continuous_fn)
            jitted_y = jitted(
                0.0,
                model.x.build(),
                model.xd.build(),
                model.u.build({"Root::vector": vector}),
                model.p.build(),
            )[2]
            jitted_result = model.y.read(jitted_y)
            for name, reference in expected.items():
                np.testing.assert_allclose(
                    _flat(jitted_result[name]),
                    np.asarray(reference).reshape(-1),
                    rtol=1e-11,
                    atol=1e-12,
                )


@pytest.mark.parametrize("backend", (targets.numpy, targets.jax))
def test_functional_array_operations_execute_on_supported_backends(
    backend: BuiltinTarget,
) -> None:
    vector = np.array([3.0, -1.0, 2.0])
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(FunctionalArraySystem.build("Root")),
            target=backend,
        )
    )
    inputs = model.u.build({"Root::vector": vector})
    y = model.continuous_fn(
        0.0, model.x.build(), model.xd.build(), inputs, model.p.build()
    )[2]
    result = model.y.read(y)
    expected = {
        "argmax": np.argmax(vector),
        "argmin": np.argmin(vector),
        "update_at": np.array([3.0, 9.0, 2.0]),
        "add_at": np.array([3.0, 8.0, 2.0]),
        "stop_gradient": vector,
        "ste": vector + 1.0,
    }
    for name, reference in expected.items():
        np.testing.assert_allclose(
            _flat(result[name]), np.asarray(reference).reshape(-1), rtol=0.0, atol=0.0
        )
    if backend.name == "jax":
        jitted = jax.jit(model.continuous_fn)
        jitted_y = jitted(
            0.0, model.x.build(), model.xd.build(), inputs, model.p.build()
        )[2]
        np.testing.assert_allclose(_flat(jitted_y), _flat(y), rtol=0.0, atol=0.0)


@pytest.mark.skipif(shutil.which("cmake") is None, reason="cmake is not installed")
def test_all_casadi_supported_operation_families_run_through_native(tmp_path) -> None:
    """One native module covers every operation family supported by CasADi."""
    casadi_model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                NativeOperationSystem.build("Root"),
                context=core.OperationContext(
                    cache="reuse", store=tmp_path / "artifacts"
                ),
            ),
            target=targets.casadi,
            context=core.OperationContext(cache="reuse", store=tmp_path / "artifacts"),
        )
    )
    native_model = runtime.bind(
        core.compiler.compile(
            casadi_model.program,
            target=targets.NativeTarget(),
            options=CompileOptions(
                prune_unused=casadi_model.target_program.description.prune_unused
            ),
        )
    )
    inputs = {
        "Root::matrix": np.array([[3.0, 0.2, 0.1], [0.1, 2.5, 0.3], [0.2, 0.1, 2.0]]),
        "Root::a": np.array([1.2, 1.4, 1.6]),
        "Root::b": np.array([1.1, 1.3, 1.5]),
    }
    casadi_u = casadi_model.u.build(inputs)
    native_u = native_model.u.build(inputs)
    casadi_y = casadi_model.continuous_fn(
        0.0,
        casadi_model.x.build(),
        casadi_model.xd.build(),
        casadi_u,
        casadi_model.p.build(),
    )[2]
    native_y = native_model.continuous_fn(
        0.0,
        native_model.x.build(),
        native_model.xd.build(),
        native_u,
        native_model.p.build(),
    )[2]
    np.testing.assert_allclose(_flat(native_y), _flat(casadi_y), rtol=1e-12, atol=1e-12)


def test_concatenate_assembles_scalars_and_vectors_on_every_backend() -> None:
    """A scalar is one storage element when assembling a public flat vector."""

    @fr.block
    def Combine() -> None:
        scalar = fr.input("scalar", 1)
        vector = fr.input("vector", 2)
        fr.output("combined", fr.math.concatenate([scalar, vector, scalar + 1.0]))

    @fr.system
    def System() -> None:
        scalar = fr.input("scalar", 1)
        vector = fr.input("vector", 2)
        combine = Combine("combine")
        fr.connect(scalar, combine.scalar)
        fr.connect(vector, combine.vector)
        fr.export(combined=combine.combined)

    for backend in (targets.numpy, targets.casadi, targets.jax):
        model = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(System.build("Root")),
                target=backend,
            )
        )
        u = model.u.build({"Root::scalar": 2.0, "Root::vector": [3.0, 4.0]})
        y = model.continuous_fn(
            0.0, model.x.build(), model.xd.build(), u, model.p.build()
        )[2]
        assert model.n_y == 4
        np.testing.assert_allclose(
            _flat(y), np.array([2.0, 3.0, 4.0, 3.0]), rtol=0.0, atol=0.0
        )


def test_vector_and_matrix_normalize_scalar_storage_on_every_backend() -> None:
    """Dynamic constructors accept scalar signals stored as length-one arrays."""

    @fr.block
    def Assemble() -> None:
        a = fr.input("a", 1)
        b = fr.input("b", 1)
        fr.output("vector", fr.math.vector([a, b + 1.0, 3.0]))
        fr.output("matrix", fr.math.matrix([[a, b], [b + 1.0, a + 2.0]]))

    @fr.system
    def System() -> None:
        a = fr.input("a", 1)
        b = fr.input("b", 1)
        assemble = Assemble("assemble")
        fr.connect(a, assemble.a)
        fr.connect(b, assemble.b)
        fr.export(vector=assemble.vector, matrix=assemble.matrix)

    for backend in (targets.numpy, targets.casadi, targets.jax):
        model = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(System.build("Root")),
                target=backend,
            )
        )
        u = model.u.build({"Root::a": 1.0, "Root::b": 2.0})
        y = model.continuous_fn(
            0.0, model.x.build(), model.xd.build(), u, model.p.build()
        )[2]
        result = model.y.read(y)
        np.testing.assert_allclose(_flat(result["vector"]), np.array([1.0, 3.0, 3.0]))
        np.testing.assert_allclose(
            _flat(result["matrix"]), np.array([1.0, 2.0, 3.0, 3.0])
        )


def test_dynamic_array_constructors_handle_mixed_literal_rows() -> None:
    """Literal-row folding must not bypass dynamic scalar normalization."""

    @fr.block
    def Assemble() -> None:
        value = fr.input("value", (1,))
        memory = fr.dstate("memory", (1,))
        gain = fr.param("gain", default=[0.3])
        sine = fr.math.sin(value[0])
        algebraic = (value[0] + gain[0]) * memory[0]
        fr.output(
            "partial_literal_rows",
            fr.math.matrix([[1.0, sine], [0.0, 1.0]]),
        )
        fr.output(
            "dynamic_diagonal",
            fr.math.matrix([[sine, 0.0], [0.0, algebraic]]),
        )
        fr.output(
            "multiple_dynamic",
            fr.math.matrix([[sine, algebraic], [memory[0], gain[0]]]),
        )
        fr.output("vector", fr.math.vector([1.0, sine, algebraic]))
        fr.next_step({memory: memory})

    @fr.system
    def System() -> None:
        value = fr.input("value", (1,))
        assemble = Assemble("assemble")
        fr.connect(value, assemble.value)
        fr.export(
            partial_literal_rows=assemble.partial_literal_rows,
            dynamic_diagonal=assemble.dynamic_diagonal,
            multiple_dynamic=assemble.multiple_dynamic,
            vector=assemble.vector,
        )

    sine = np.sin(0.2)
    algebraic = (0.2 + 0.3) * 0.4
    expected = {
        "partial_literal_rows": np.array([[1.0, sine], [0.0, 1.0]]),
        "dynamic_diagonal": np.array([[sine, 0.0], [0.0, algebraic]]),
        "multiple_dynamic": np.array([[sine, algebraic], [0.4, 0.3]]),
        "vector": np.array([1.0, sine, algebraic]),
    }

    for backend in (targets.numpy, targets.casadi, targets.jax):
        model = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(System.build("Root")),
                target=backend,
            )
        )
        args = (
            0.0,
            model.x.build(),
            model.xd.build({"Root.assemble::memory": [0.4]}),
            model.u.build({"Root::value": [0.2]}),
            model.p.build(),
        )
        y = model.continuous_fn(*args)[2]
        result = model.y.read(y)
        for name, reference in expected.items():
            assert model.y.info(name).dim == reference.shape
            if reference.ndim == 2:
                assert result[name].shape == reference.shape
            np.testing.assert_allclose(
                _flat(result[name]), reference.reshape(-1), rtol=1e-12, atol=1e-12
            )

        if backend.name == "jax":
            jitted_y = jax.jit(model.continuous_fn)(*args)[2]
            np.testing.assert_allclose(
                _flat(jitted_y), _flat(y), rtol=1e-12, atol=1e-12
            )


def test_matmul_restores_declared_one_element_vector_rank() -> None:
    """A ``(1,)`` signal participates in matrix algebra, not scalar broadcast."""

    @fr.block
    def Multiply() -> None:
        value = fr.input("value", (1,))
        column_matrix = fr.input("column_matrix", (3, 1))
        row_matrix = fr.input("row_matrix", (1, 3))
        fr.output("column_result", column_matrix @ value)
        fr.output("row_result", value @ row_matrix)

    @fr.system
    def System() -> None:
        value = fr.input("value", (1,))
        column_matrix = fr.input("column_matrix", (3, 1))
        row_matrix = fr.input("row_matrix", (1, 3))
        multiply = Multiply("multiply")
        fr.connect(value, multiply.value)
        fr.connect(column_matrix, multiply.column_matrix)
        fr.connect(row_matrix, multiply.row_matrix)
        fr.export(
            column_result=multiply.column_result,
            row_result=multiply.row_result,
        )

    inputs = {
        "Root::value": [2.0],
        "Root::column_matrix": [[1.0], [2.0], [3.0]],
        "Root::row_matrix": [[4.0, 5.0, 6.0]],
    }
    for backend in (targets.numpy, targets.casadi, targets.jax):
        model = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(System.build("Root")),
                target=backend,
            )
        )
        y = model.continuous_fn(
            0.0,
            model.x.build(),
            model.xd.build(),
            model.u.build(inputs),
            model.p.build(),
        )[2]
        result = model.y.read(y)
        np.testing.assert_allclose(
            _flat(result["column_result"]), np.array([2.0, 4.0, 6.0])
        )
        np.testing.assert_allclose(
            _flat(result["row_result"]), np.array([8.0, 10.0, 12.0])
        )


def test_registered_operations_have_an_explicit_conformance_home() -> None:
    registry = json.loads(registered_ops_json())
    registered = set(registry)
    covered = {case.name for case in UNARY_CASES + BINARY_CASES} | {
        "const",
        "time",
        "scalar",
        "vector",
        "matrix",
        "zeros",
        "ones",
        "eye",
        "reshape",
        "concatenate",
        "stack",
        "flatten",
        "squeeze",
        "unsqueeze",
        "expand_dims",
        "smooth_norm",
        "smooth_clip",
        "smooth_sqrt",
        "clip",
        "matmul",
        "transpose",
        "dot",
        "cross",
        "norm",
        "det",
        "inv",
        "solve",
        "where",
        "if_else",
        "logic_and",
        "logic_or",
        "logic_not",
        "sum",
        "mean",
        "prod",
        "max_reduce",
        "min_reduce",
        "argmax",
        "argmin",
        "getitem",
        "get_at",
        "update_at",
        "add_at",
        "polyval",
        "stop_gradient",
        "ste",
        "call",
        "resource_call",
    }
    assert registered == covered


def test_call_rejects_python_objects_without_registered_definition() -> None:
    with pytest.raises(TypeError, match="registered OperatorDefinition"):
        fr.math.call(object())  # type: ignore[arg-type]


@pytest.mark.parametrize("backend", (targets.numpy, targets.casadi, targets.jax))
def test_split_statically_expands_to_typed_slices(
    backend: BuiltinTarget,
) -> None:
    @fr.block
    def Split() -> None:
        vector = fr.input("vector", 6)
        matrix = fr.input("matrix", (3, 4))
        vector_parts = fr.math.split(vector, 3)
        row_parts = fr.math.split(matrix, [1, -1], axis=0)
        column_parts = fr.math.split(matrix, [1, 9], axis=-1)
        for index, part in enumerate(vector_parts):
            fr.output(f"vector_{index}", part)
        for index, part in enumerate(row_parts):
            fr.output(f"rows_{index}", part)
        for index, part in enumerate(column_parts):
            fr.output(f"columns_{index}", part)

    @fr.system
    def System() -> None:
        vector = fr.input("vector", 6)
        matrix = fr.input("matrix", (3, 4))
        split = Split("split")
        fr.connect(vector, split.vector)
        fr.connect(matrix, split.matrix)
        fr.export(
            **{
                name: split[name]
                for name in (
                    "vector_0",
                    "vector_1",
                    "vector_2",
                    "rows_0",
                    "rows_1",
                    "rows_2",
                    "columns_0",
                    "columns_1",
                    "columns_2",
                )
            }
        )

    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(System.build("Root")),
            target=backend,
        )
    )
    vector = np.arange(6.0)
    matrix = np.arange(12.0).reshape(3, 4)
    inputs = model.u.build({"Root::vector": vector, "Root::matrix": matrix})
    y = model.continuous_fn(
        0.0, model.x.build(), model.xd.build(), inputs, model.p.build()
    )[2]
    result = model.y.read(y)
    expected = {
        "vector_0": vector[:2],
        "vector_1": vector[2:4],
        "vector_2": vector[4:],
        "rows_0": matrix[:1, :],
        "rows_1": matrix[1:2, :],
        "rows_2": matrix[2:, :],
        "columns_0": matrix[:, :1],
        "columns_1": matrix[:, 1:4],
        "columns_2": matrix[:, 4:4],
    }
    for name, reference in expected.items():
        np.testing.assert_allclose(_flat(result[name]), reference.reshape(-1))

    expression_ops: set[str] = set()
    pending = [
        entry.expr
        for program in model.program.plan.block_programs.values()
        for entry in (
            *program.dynamics_entries,
            *program.next_step_entries,
            *program.constraint_entries,
        )
    ]
    pending.extend(
        expression
        for program in model.program.plan.block_programs.values()
        for expression in (
            *program.state_outputs.values(),
            *program.input_outputs.values(),
            *program.effects.values(),
        )
    )
    while pending:
        expression = pending.pop()
        if expression.op is not None:
            expression_ops.add(expression.op)
        if expression.expr is not None:
            pending.append(expression.expr)
        if expression.args is not None:
            pending.extend(expression.args)
        if expression.kwargs is not None:
            pending.extend(expression.kwargs.values())
        if expression.items is not None:
            pending.extend(expression.items)
    assert "split" not in expression_ops
    assert "getitem" in expression_ops

    if backend.name == "jax":
        jitted_y = jax.jit(model.continuous_fn)(
            0.0, model.x.build(), model.xd.build(), inputs, model.p.build()
        )[2]
        np.testing.assert_allclose(_flat(jitted_y), _flat(y))
        jacobian = jax.jacfwd(
            lambda current_u: model.continuous_fn(
                0.0,
                model.x.build(),
                model.xd.build(),
                current_u,
                model.p.build(),
            )[2]
        )(inputs)
        assert np.isfinite(np.asarray(jacobian)).all()
    elif backend.name == "casadi":
        symbolic_u = ca.SX.sym("split_u", model.n_u)
        symbolic_y = model.continuous_fn(
            0.0,
            model.x.build(),
            model.xd.build(),
            symbolic_u,
            model.p.build(),
        )[2]
        jacobian = ca.Function(
            "split_jacobian", [symbolic_u], [ca.jacobian(symbolic_y, symbolic_u)]
        )(inputs)
        assert np.isfinite(np.asarray(ca.DM(jacobian))).all()


@pytest.mark.parametrize(
    ("indices_or_sections", "axis", "error", "message"),
    (
        (0, 0, ValueError, "positive"),
        (-2, 0, ValueError, "positive"),
        (4, 0, ValueError, "not divisible"),
        ([1, 1.5], 0, TypeError, "integers"),
        (2, 1, ValueError, "out of bounds"),
        (2, 0.5, TypeError, "axis must be an integer"),
    ),
)
def test_split_rejects_invalid_static_declarations(
    indices_or_sections: int | list[int],
    axis: int | float,
    error: type[Exception],
    message: str,
) -> None:
    with pytest.raises(error, match=message):
        fr.math.split(
            fr.math.vector([1.0, 2.0, 3.0]),
            indices_or_sections,
            cast(int, axis),
        )


@pytest.mark.parametrize("backend_name", ("numpy", "casadi", "jax"))
def test_time_reads_evaluation_time_without_an_external_input(
    backend_name: str,
) -> None:
    @fr.system
    def Clock() -> None:
        fr.export(time=fr.time())

    target = {
        "numpy": targets.numpy,
        "casadi": targets.casadi,
        "jax": targets.jax,
    }[backend_name]
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(Clock.build("Root")),
            target=target,
        )
    )
    assert model.n_u == 0
    args = (model.x.build(), model.xd.build(), model.u.build(), model.p.default())
    for t in (0.0, 0.0037, 0.2):
        result = model.continuous_fn(t, *args)
        np.testing.assert_allclose(_flat(result.y), [t], rtol=0.0, atol=1e-12)
