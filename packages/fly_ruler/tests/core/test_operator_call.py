"""用户算子通过公开声明、编译和产物入口验证。"""

import json
import os
import subprocess
import sys
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import fly_ruler_core as fr
import numpy as np
import pytest
from fly_ruler_core._core import operator_call


def test_registered_numpy_call_round_trip(tmp_path: Path) -> None:
    definition = fr.ops.OperatorDefinition(
        id="test.operator.square",
        version="1",
        inputs=(fr.ops.TensorSpec((3,)),),
        output=fr.ops.TensorSpec((3,)),
        attributes={"scale": fr.ops.AttributeSpec("float", default=2.0)},
        contract="y = scale * x**2",
    )
    fr.ops.register(
        definition,
        {
            "numpy": fr.ops.BackendImplementation(
                factory=lambda attributes: lambda x: float(attributes["scale"]) * x**2,
                revision="1",
            )
        },
    )

    @fr.block
    def Square() -> None:
        x = fr.input("x", (3,))
        fr.output("y", fr.math.call(definition, x))

    @fr.system
    def Root() -> None:
        x = fr.input("x", (3,))
        square = Square("square")
        x >> square.x
        fr.export(y=square.y)

    model = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path / "cache")).compile(
        Root.build("Root"), target=fr.targets.numpy
    )
    args = (
        0.0,
        model.x.build(),
        model.xd.build(),
        model.u.build({"Root::x": [1.0, 2.0, 3.0]}),
        model.p.default(),
    )
    np.testing.assert_allclose(model.continuous_fn(*args).y, [2.0, 8.0, 18.0])
    artifact = fr.Compiler().save(model, output_dir=tmp_path / "saved")
    restored = fr.Compiler.load(artifact.path, target=fr.targets.numpy)
    np.testing.assert_allclose(restored.continuous_fn(*args).y, [2.0, 8.0, 18.0])


EXAMPLE_DIR = Path(__file__).resolve().parents[2] / "examples" / "core"
sys.path.insert(0, str(EXAMPLE_DIR))
import operators as provider  # noqa: E402


@pytest.fixture(autouse=True)
def isolated_operator_registry(monkeypatch: pytest.MonkeyPatch) -> None:
    # Only test isolation changes the registry; applications register explicitly.
    monkeypatch.setattr(fr.ops, "_REGISTRY", {})


@pytest.mark.parametrize("backend", ["numpy", "jax", "torch", "casadi"])
def test_provider_compiles_caches_and_loads_each_backend(
    tmp_path: Path, backend: str
) -> None:
    pytest.importorskip(backend)
    provider.register_provider()
    target = {
        "numpy": fr.targets.numpy,
        "jax": fr.targets.jax,
        "torch": fr.targets.TorchTarget(dtype="float64"),
        "casadi": fr.targets.casadi,
    }[backend]
    compiler = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path / "cache"))
    model = compiler.compile(provider.SquareSystem.build("Root"), target=target)
    args = (
        0.0,
        model.x.build(),
        model.xd.build(),
        model.u.build({"Root::x": [1.0, 2.0, 3.0]}),
        model.p.default(),
    )
    np.testing.assert_allclose(
        model.to_numpy(model.continuous_fn(*args).y).reshape(-1), [2.5, 8.5, 18.5]
    )
    artifact = compiler.save(model, output_dir=tmp_path / "saved")
    restored = compiler.load(artifact.path, target=target)
    np.testing.assert_allclose(
        restored.to_numpy(restored.continuous_fn(*args).y).reshape(-1), [2.5, 8.5, 18.5]
    )
    with patch(
        "fly_ruler_core.codegen.python.generator._PythonModuleGenerator.compile",
        side_effect=AssertionError("cache hit must not lower"),
    ):
        cached = compiler.compile(provider.SquareSystem.build("Root"), target=target)
    assert cached.artifact is not None and cached.artifact.cache_hit
    schema = json.loads(provider.SquareSystem.build("Root").to_json())
    graph = schema["blocks"]["Root.square"]["output_exprs"]["y"]
    assert any(
        node.get("call", {}).get("definition", {}).get("id") == provider.DEFINITION.id
        for node in graph["nodes"]
    )
    assert "factory" not in json.dumps(schema)
    assert artifact.metadata["operators"][0]["revision"] == "1"


@pytest.mark.parametrize("backend", ["jax", "torch", "casadi"])
def test_system_jacobian_uses_provider_derivative(tmp_path: Path, backend: str) -> None:
    pytest.importorskip(backend)
    provider.register_provider()
    target = {
        "jax": fr.targets.jax,
        "torch": fr.targets.TorchTarget(dtype="float64"),
        "casadi": fr.targets.casadi,
    }[backend]
    model = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path)).compile(
        provider.SquareJacobianSystem.build("Root"), target=target
    )
    result = model.continuous_fn(
        0.0,
        model.x.build(),
        model.xd.build(),
        model.u.build({"Root::x": [1.0, 2.0, 3.0]}),
        model.p.default(),
    )
    gain = model.y.read(result.y)["gain"]
    np.testing.assert_allclose(model.to_numpy(gain), np.diag([4.0, 8.0, 12.0]))


def test_jax_jit_linearize_four_directions_vmap_scan_and_restore(
    tmp_path: Path,
) -> None:
    import jax
    import jax.numpy as jnp

    provider.register_provider()
    model = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path)).compile(
        provider.SquareSystem.build("Root"), target=fr.targets.jax
    )
    args = (0.0, model.x.build(), model.xd.build(), model.p.default())

    def evaluate(u):
        return model.continuous_fn(args[0], args[1], args[2], u, args[3]).y

    primal = jnp.array([1.0, 2.0, 3.0])
    seeds = jnp.array(
        [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0], [1.0, -2.0, 3.0]]
    )
    value, linear = jax.linearize(evaluate, primal)
    directions = jax.jit(jax.vmap(linear))(seeds)
    np.testing.assert_allclose(value, [2.5, 8.5, 18.5])
    np.testing.assert_allclose(directions, np.asarray(seeds) * [4.0, 8.0, 12.0])
    np.testing.assert_allclose(
        jax.jvp(evaluate, (primal,), (seeds[3],))[1], directions[3]
    )
    samples = jax.jit(jax.vmap(evaluate))(jnp.stack([primal, primal + 1.0]))
    np.testing.assert_allclose(
        samples, 2.0 * np.asarray(jnp.stack([primal, primal + 1.0])) ** 2 + 0.5
    )

    def step(carry, _):
        output, tangent = jax.linearize(evaluate, carry)
        return carry + 0.1, (output, jax.vmap(tangent)(seeds))

    _, (outputs, tangents) = jax.jit(lambda x: jax.lax.scan(step, x, None, length=4))(
        primal
    )
    np.testing.assert_allclose(
        tangents[-1], np.asarray(seeds) * 4.0 * (np.asarray(primal) + 0.3)
    )
    artifact = fr.Compiler().save(model, output_dir=tmp_path / "saved")
    restored = fr.Compiler.load(artifact.path, target=fr.targets.jax)

    def restored_fn(u):
        return restored.continuous_fn(0.0, args[1], args[2], u, args[3]).y

    np.testing.assert_allclose(
        jax.jit(jax.jvp, static_argnums=0)(restored_fn, (primal,), (seeds[3],))[1],
        directions[3],
    )
    jax.block_until_ready(outputs)


@pytest.mark.parametrize("backend", ["numpy", "jax", "casadi", "native"])
def test_new_process_explicit_registration_and_revision_failure(
    tmp_path: Path, backend: str
) -> None:
    provider.register_provider()
    compiler = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path / "cache"))
    target = {
        "numpy": fr.targets.numpy,
        "jax": fr.targets.jax,
        "casadi": fr.targets.casadi,
        "native": fr.targets.NativeTarget(
            build=fr.targets.NativeBuildOptions(parallel_jobs=2)
        ),
    }[backend]
    model = compiler.compile(provider.SquareSystem.build("Root"), target=target)
    artifact = compiler.save(model, output_dir=tmp_path / "saved")
    code = """
import sys, json
import fly_ruler_core as fr
import operators
import numpy as np
mode, backend, path = sys.argv[1:]
if mode != 'missing': operators.register_provider('2' if mode == 'revision' else '1')
if mode == 'version':
    from dataclasses import replace
    # Only a different semantic version is available in this process.
    fr.ops._REGISTRY.clear()
    fr.ops.register(
        replace(operators.DEFINITION, version='2'),
        {'numpy':fr.ops.BackendImplementation(operators.numpy_factory,'1')})
target={'numpy':fr.targets.numpy,'jax':fr.targets.jax,
        'casadi':fr.targets.casadi,'native':fr.targets.NativeTarget()}[backend]
try:
    model=fr.Compiler.load(path,target=target)
except fr.ops.OperatorError as error:
    print(json.dumps({'id':error.operator_id,'path':error.path,'capability':error.capability}));sys.exit(3)
args=(0.,model.x.build(),model.xd.build(),model.u.build({'Root::x':[1.,2.,3.]}),model.p.default())
np.testing.assert_allclose(model.to_numpy(model.continuous_fn(*args).y).reshape(-1),[2.5,8.5,18.5])
if backend == 'jax':
 import jax,jax.numpy as jnp
 f=lambda u:model.continuous_fn(0.,args[1],args[2],u,args[4]).y
 np.testing.assert_allclose(jax.jvp(f,(jnp.array([1.,2.,3.]),),(jnp.ones(3),))[1],[4.,8.,12.])
print('loaded')
"""
    env = os.environ | {
        "PYTHONPATH": str(EXAMPLE_DIR),
        "JAX_PLATFORMS": "cpu",
        "JAX_ENABLE_X64": "true",
    }
    for mode, capability in [
        ("ok", None),
        ("missing", "definition"),
        ("revision", "revision"),
        ("version", "definition"),
    ]:
        run = subprocess.run(
            [sys.executable, "-c", code, mode, backend, str(artifact.path)],
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
        )
        assert run.returncode == (0 if capability is None else 3), (
            run.stdout + run.stderr
        )
        if capability:
            error = json.loads(run.stdout)
            assert error["id"] == provider.DEFINITION.id
            assert error["path"] == "Root.square::y"
            assert error["capability"] == capability


def test_registration_conflicts_and_declaration_validation() -> None:
    provider.register_provider()
    provider.register_provider()  # An identical explicit registration is idempotent.
    with pytest.raises(ValueError, match="Conflicting"):
        provider.register_provider("2")
    with pytest.raises(fr.ops.OperatorError, match="declaration"):
        fr.math.call(replace(provider.DEFINITION, id="missing"), np.ones(3))
    with pytest.raises(ValueError, match="input 0"):
        fr.math.call(provider.DEFINITION, np.ones(2))
    with pytest.raises(ValueError, match="expects 1 inputs"):
        fr.math.call(provider.DEFINITION)
    with pytest.raises(TypeError, match="Static attribute"):
        fr.math.call(provider.DEFINITION, np.ones(3), scale=np.ones(3))
    with pytest.raises(ValueError, match="Unknown attributes"):
        fr.math.call(provider.DEFINITION, np.ones(3), missing=1)
    with pytest.raises(TypeError, match="Static attribute"):
        fr.math.call(provider.DEFINITION, np.ones(3), scale=True)
    for shape in [(0,), (2, 2, 2)]:
        with pytest.raises(ValueError):
            fr.ops.TensorSpec(shape)
    with pytest.raises(ValueError):
        fr.ops.AttributeSpec("float", default=float("nan"))
    with pytest.raises(ValueError):
        fr.ops.AttributeSpec("int", default=3, maximum=2)
    # Rust checks the same persisted attributes independently of the Python wrapper.
    schema = fr.ops._call_schema(provider.DEFINITION, {})
    schema["attributes"]["scale"] = "not a number"
    with pytest.raises(ValueError, match="attribute scale"):
        operator_call(json.dumps(schema), np.ones(3))
    with pytest.raises(TypeError, match="registered OperatorDefinition"):
        fr.math.call(lambda x: x, np.ones(3))


def test_missing_backend_jvp_and_codegen_capabilities(tmp_path: Path) -> None:
    definition = provider.DEFINITION
    fr.ops.register(
        definition, {"numpy": fr.ops.BackendImplementation(provider.numpy_factory, "1")}
    )
    with pytest.raises(fr.ops.OperatorError, match="backend=casadi capability=value"):
        fr.Compiler(fr.CompilerSpec(cache_policy="off")).compile(
            provider.SquareSystem.build("Root"), target=fr.targets.casadi
        )
    fr.ops._REGISTRY.clear()
    fr.ops.register(
        definition,
        {
            "jax": fr.ops.BackendImplementation(
                provider.jax_factory, "1", frozenset({"value", "jit", "vjp"})
            )
        },
    )
    with pytest.raises(fr.ops.OperatorError, match="capability=jvp"):
        fr.Compiler(fr.CompilerSpec(cache_policy="off")).compile(
            provider.SquareJacobianSystem.build("Root"), target=fr.targets.jax
        )
    fr.ops._REGISTRY.clear()
    fr.ops.register(
        definition,
        {
            "casadi": fr.ops.BackendImplementation(
                provider.casadi_factory, "1", frozenset({"value", "symbolic_ad"})
            )
        },
    )
    model = fr.Compiler(fr.CompilerSpec(cache_policy="off")).compile(
        provider.SquareSystem.build("Root"), target=fr.targets.casadi
    )
    with pytest.raises(fr.ops.OperatorError, match="capability=codegen"):
        fr.Compiler(fr.CompilerSpec(cache_policy="off")).convert(
            model, target=fr.targets.NativeTarget()
        )
    with pytest.raises(fr.ops.OperatorError, match="capability=codegen"):
        fr.Compiler(fr.CompilerSpec(cache_policy="off")).export(
            model, target=fr.targets.CppTarget(), output_dir=tmp_path / "project"
        )


def test_call_identity_preserved_in_synthetic_outputs_and_cse(tmp_path: Path) -> None:
    evaluations = []

    def factory(attributes):
        value = provider.numpy_factory(attributes)

        def evaluate(x):
            evaluations.append(x)
            return value(x)

        return evaluate

    fr.ops.register(
        provider.DEFINITION, {"numpy": fr.ops.BackendImplementation(factory, "1")}
    )

    @fr.system
    def Direct() -> None:
        x = fr.input("x", (3,))
        a = fr.math.call(provider.DEFINITION, x, scale=2.0)
        b = fr.math.call(provider.DEFINITION, x, scale=3.0)
        fr.export(y=a + b + a)

    model = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path)).compile(
        Direct.build("Root"), target=fr.targets.numpy
    )
    args = (
        0.0,
        model.x.build(),
        model.xd.build(),
        model.u.build({"Root::x": [1.0, 2.0, 3.0]}),
        model.p.default(),
    )
    np.testing.assert_allclose(
        model.continuous_fn(*args).y, 7.0 * np.array([1.0, 2.0, 3.0]) ** 2 + 1.5
    )
    assert (
        len(evaluations) == 2
    )  # Identical calls are evaluated once; attributes distinguish calls.
    assert json.loads(model.inspect.raw_plan._operator_calls_json())


@pytest.mark.parametrize("backend", ["numpy", "jax", "torch", "casadi", "native"])
def test_matrix_multi_input_row_major_values(tmp_path: Path, backend: str) -> None:
    definition = fr.ops.OperatorDefinition(
        "test.affine_matrix",
        "1",
        (fr.ops.TensorSpec((2, 3)), fr.ops.TensorSpec((3,)), fr.ops.TensorSpec((2,))),
        fr.ops.TensorSpec((2,)),
        "y = A @ x + b; every input is differentiable",
    )
    fr.ops.register(
        definition,
        {
            "numpy": fr.ops.BackendImplementation(
                lambda _: lambda A, x, b: A @ x + b, "1"
            ),
            "jax": fr.ops.BackendImplementation(
                lambda _: lambda A, x, b: A @ x + b,
                "1",
                frozenset({"value", "jit", "jvp", "vjp", "vmap"}),
            ),
            "torch": fr.ops.BackendImplementation(
                lambda _: lambda A, x, b: A @ x + b, "1", frozenset({"value", "vjp"})
            ),
            "casadi": fr.ops.BackendImplementation(
                lambda _: lambda A, x, b: A @ x + b,
                "1",
                frozenset({"value", "symbolic_ad", "codegen"}),
            ),
        },
    )

    @fr.system
    def Matrix() -> None:
        A = fr.input("A", (2, 3))
        x = fr.input("x", (3,))
        b = fr.input("b", (2,))
        fr.export(y=fr.math.call(definition, A, x, b))

    target = {
        "numpy": fr.targets.numpy,
        "jax": fr.targets.jax,
        "torch": fr.targets.TorchTarget(dtype="float64"),
        "casadi": fr.targets.casadi,
        "native": fr.targets.NativeTarget(),
    }[backend]
    compiler = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path))
    model = compiler.compile(Matrix.build("Root"), target=target)
    inputs = {
        "Root::A": [[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]],
        "Root::x": [2.0, -1.0, 3.0],
        "Root::b": [7.0, -2.0],
    }
    args = (
        0.0,
        model.x.build(),
        model.xd.build(),
        model.u.build(inputs),
        model.p.default(),
    )
    np.testing.assert_allclose(
        model.to_numpy(model.continuous_fn(*args).y).reshape(-1), [16.0, 19.0]
    )


def test_four_direction_linearization_reuses_one_user_factorization(
    tmp_path: Path,
) -> None:
    import jax
    import jax.numpy as jnp
    import jax.scipy.linalg as jl
    from jax.extend.core import ClosedJaxpr, Jaxpr

    definition = fr.ops.OperatorDefinition(
        "test.spd_solve",
        "1",
        (fr.ops.TensorSpec((3, 3)), fr.ops.TensorSpec((3,))),
        fr.ops.TensorSpec((3,)),
        "A is symmetric positive definite; z=A^-1 b; dz=A^-1(db-dA z)",
    )

    def factory(_):
        @jax.custom_jvp
        def solve(A, b):
            return jl.cho_solve((jnp.linalg.cholesky(A), True), b)

        @solve.defjvp
        def solve_jvp(primals, tangents):
            A, b = primals
            dA, db = tangents
            L = jnp.linalg.cholesky(A)
            z = jl.cho_solve((L, True), b)
            return z, jl.cho_solve((L, True), db - dA @ z)

        return solve

    fr.ops.register(
        definition,
        {
            "jax": fr.ops.BackendImplementation(
                factory, "1", frozenset({"value", "jvp", "vjp", "jit", "vmap"})
            )
        },
    )

    @fr.system
    def Solve() -> None:
        A = fr.input("A", (3, 3))
        b = fr.input("b", (3,))
        fr.export(z=fr.math.call(definition, A, b))

    model = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path)).compile(
        Solve.build("Root"), target=fr.targets.jax
    )
    A = np.array([[4.0, 0.3, 0.2], [0.3, 3.0, -0.1], [0.2, -0.1, 2.0]])
    b = np.array([1.0, 2.0, -1.0])
    u = model.u.build({"Root::A": A, "Root::b": b})
    dAs = (
        np.array(
            [np.eye(3), np.ones((3, 3)), np.diag([1.0, -2.0, 3.0]), np.zeros((3, 3))]
        )
        * 0.1
    )
    dbs = np.array(
        [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0], [1.0, -2.0, 3.0]]
    )
    seeds = jnp.stack(
        [
            model.u.build({"Root::A": dA, "Root::b": db})
            for dA, db in zip(dAs, dbs, strict=True)
        ]
    )

    def evaluate(inputs):
        return model.continuous_fn(
            0.0, model.x.build(), model.xd.build(), inputs, model.p.default()
        ).y

    value, linear = jax.linearize(evaluate, u)
    directions = jax.jit(jax.vmap(linear))(seeds)
    expected_value = np.linalg.solve(A, b)
    expected = np.stack(
        [
            np.linalg.solve(A, db - dA @ expected_value)
            for dA, db in zip(dAs, dbs, strict=True)
        ]
    )
    np.testing.assert_allclose(value, expected_value, rtol=1e-12, atol=1e-12)
    np.testing.assert_allclose(directions, expected, rtol=1e-12, atol=1e-12)
    np.testing.assert_allclose(
        jax.jvp(evaluate, (u,), (seeds[0],))[1], expected[0], rtol=1e-12
    )
    errors = []
    for step in [1e-3, 1e-4, 1e-5]:
        finite = jax.vmap(
            lambda du, h=step: (evaluate(u + h * du) - evaluate(u - h * du)) / (2 * h)
        )(seeds)
        errors.append(float(np.max(np.abs(np.asarray(finite) - expected))))
    assert errors[1] < errors[0] * 0.05
    np.testing.assert_allclose(finite, expected, rtol=1e-8, atol=1e-9)

    def count_cholesky(node):
        if isinstance(node, Jaxpr):
            return sum(
                (eqn.primitive.name == "cholesky")
                + sum(count_cholesky(value) for value in eqn.params.values())
                for eqn in node.eqns
            )
        if isinstance(node, ClosedJaxpr):
            return count_cholesky(node.jaxpr)
        if isinstance(node, (tuple, list)):
            return sum(count_cholesky(item) for item in node)
        if isinstance(node, dict):
            return sum(count_cholesky(item) for item in node.values())
        return 0

    def combined(inputs, directions):
        z, push = jax.linearize(evaluate, inputs)
        return z, jax.vmap(push)(directions)

    # Inspect the transformed program, not Python trace counts: primal decomposition
    # occurs once, while all four tangent right-hand sides reuse the captured L.
    assert count_cholesky(jax.make_jaxpr(combined)(u, seeds)) == 1
    assert count_cholesky(jax.make_jaxpr(jax.vmap(linear))(seeds)) == 0
    jax.block_until_ready(directions)


@pytest.mark.parametrize("backend", ["numpy", "casadi", "native"])
def test_revision_invalidates_program_and_native_but_not_ir_or_plan(
    tmp_path: Path, backend: str
) -> None:
    provider.register_provider("1")
    compiler = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path / "cache"))
    target = {
        "numpy": fr.targets.numpy,
        "casadi": fr.targets.casadi,
        "native": fr.targets.NativeTarget(),
    }[backend]
    old = compiler.compile(provider.SquareSystem.build("Root"), target=target)
    saved = compiler.save(old, output_dir=tmp_path / "old")
    old_identity = old.artifact.key
    # Simulates the registry in a newly started process, without a public overwrite API.
    fr.ops._REGISTRY.clear()
    provider.register_provider("2")
    new = compiler.compile(provider.SquareSystem.build("Root"), target=target)
    assert new.artifact.key != old_identity
    for dependency in ["system", "plan"]:

        def find(artifact, kind):
            if artifact.kind == kind:
                return artifact.key
            for candidate in artifact.dependencies.values():
                key = find(candidate, kind)
                if key is not None:
                    return key
            return None

        assert find(old.artifact, dependency) == find(new.artifact, dependency)
    with pytest.raises(fr.ops.OperatorError, match="capability=revision"):
        fr.Compiler.load(saved.path, target=target)
    # Bound old functions and persisted requirements remain the old snapshot.
    args = (
        0.0,
        old.x.build(),
        old.xd.build(),
        old.u.build({"Root::x": [1.0, 2.0, 3.0]}),
        old.p.default(),
    )
    np.testing.assert_allclose(
        old.to_numpy(old.continuous_fn(*args).y).reshape(-1), [2.5, 8.5, 18.5]
    )
    again = compiler.save(old, output_dir=tmp_path / "old-again")
    assert again.metadata["operators"][0]["revision"] == "1"
    unrelated = replace(provider.DEFINITION, id="test.unrelated")
    fr.ops.register(
        unrelated, {"numpy": fr.ops.BackendImplementation(provider.numpy_factory, "5")}
    )
    warm = compiler.compile(provider.SquareSystem.build("Root"), target=target)
    assert warm.artifact.key == new.artifact.key and warm.artifact.cache_hit


@pytest.mark.parametrize("backend", ["numpy", "jax", "torch", "casadi"])
def test_output_shape_contract_is_checked(tmp_path: Path, backend: str) -> None:
    factory = {
        "numpy": provider.numpy_factory,
        "jax": provider.jax_factory,
        "torch": provider.torch_factory,
        "casadi": provider.casadi_factory,
    }[backend]

    def bad_factory(attributes):
        function = factory(attributes)
        return lambda x: function(x)[:2]

    fr.ops.register(
        provider.DEFINITION,
        {
            backend: fr.ops.BackendImplementation(
                bad_factory, "bad", frozenset({"value", "jit"})
            )
        },
    )
    target = {
        "numpy": fr.targets.numpy,
        "jax": fr.targets.jax,
        "torch": fr.targets.TorchTarget(dtype="float64"),
        "casadi": fr.targets.casadi,
    }[backend]
    with pytest.raises(ValueError, match="Operator.*(shape|expected)"):
        model = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path)).compile(
            provider.SquareSystem.build("Root"), target=target
        )
        model.continuous_fn(
            0.0,
            model.x.build(),
            model.xd.build(),
            model.u.build({"Root::x": [1.0, 2.0, 3.0]}),
            model.p.default(),
        )


def test_symbolic_provider_exports_projects_and_native_batch(tmp_path: Path) -> None:
    provider.register_provider()
    compiler = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path / "cache"))
    source = provider.SquareSystem.build("Root")
    model = compiler.compile(source, target=fr.targets.casadi)
    for target, name in [
        (fr.targets.CppTarget(project_name="operators"), "cpp"),
        (
            fr.targets.Px4Target(project_name="operators", module_name="operators"),
            "px4",
        ),
    ]:
        project = compiler.export(model, target=target, output_dir=tmp_path / name)
        assert project.artifact is not None
        assert project.artifact.file(
            fr.artifacts.ArtifactFile.GENERATED_C_SOURCE
        ).is_file()
        assert project.artifact.metadata["operators"][0]["revision"] == "1"
    batch = compiler.convert(
        model,
        target=fr.targets.NativeBatchTarget(
            batch_size=4, build=fr.targets.NativeBuildOptions(parallel_jobs=2)
        ),
    )
    args = (
        0.0,
        batch.x.build(),
        batch.xd.build(),
        batch.u.build({"Root::x": np.tile([1.0, 2.0, 3.0], (4, 1))}),
        batch.p.default(),
    )
    np.testing.assert_allclose(
        batch.continuous_fn(*args).y, np.tile([2.5, 8.5, 18.5], (4, 1))
    )
    bundle = compiler.save(batch, output_dir=tmp_path / "batch")
    restored = compiler.load(
        bundle.path, target=fr.targets.NativeBatchTarget(batch_size=4)
    )
    np.testing.assert_allclose(
        restored.continuous_fn(*args).y, batch.continuous_fn(*args).y
    )


def test_pruned_call_does_not_require_dead_backend(tmp_path: Path) -> None:
    fr.ops.register(
        provider.DEFINITION,
        {"numpy": fr.ops.BackendImplementation(provider.numpy_factory, "1")},
    )

    @fr.block
    def Mixed() -> None:
        x = fr.input("x", (3,))
        fr.output("live", x + 1.0)
        fr.output("dead", fr.math.call(provider.DEFINITION, x))

    @fr.system
    def Root() -> None:
        x = fr.input("x", (3,))
        block = Mixed("mixed")
        x >> block.x
        fr.export(y=block.live)

    compiler = fr.Compiler(
        fr.CompilerSpec(artifact_dir=tmp_path / "cache", prune_unused=True)
    )
    model = compiler.compile(Root.build("Root"), target=fr.targets.casadi)
    assert json.loads(model.inspect.raw_plan._operator_calls_json()) == []
    bundle = compiler.save(model, output_dir=tmp_path / "saved")
    assert "operators" not in bundle.metadata
    fr.ops._REGISTRY.clear()
    restored = compiler.load(bundle.path, target=fr.targets.casadi)
    np.testing.assert_allclose(
        restored.to_numpy(
            restored.continuous_fn(
                0.0,
                restored.x.build(),
                restored.xd.build(),
                restored.u.build({"Root::x": [1.0, 2.0, 3.0]}),
                restored.p.default(),
            ).y
        ).reshape(-1),
        [2.0, 3.0, 4.0],
    )
    fr.ops.register(
        provider.DEFINITION,
        {"numpy": fr.ops.BackendImplementation(provider.numpy_factory, "1")},
    )
    with pytest.raises(fr.ops.OperatorError, match="Root.mixed::dead"):
        fr.Compiler(fr.CompilerSpec(cache_policy="off", prune_unused=False)).compile(
            Root.build("Root"), target=fr.targets.casadi
        )


def test_jax_vjp_only_provider_is_not_forward_derivative_capability(
    tmp_path: Path,
) -> None:
    import jax
    import jax.numpy as jnp

    def factory(attributes):
        scale, bias = float(attributes["scale"]), float(attributes["bias"])

        @jax.custom_vjp
        def square(x):
            return scale * x**2 + bias

        square.defvjp(lambda x: (square(x), x), lambda x, dy: (2 * scale * x * dy,))
        return square

    fr.ops.register(
        provider.DEFINITION,
        {
            "jax": fr.ops.BackendImplementation(
                factory, "1", frozenset({"value", "jit", "vjp", "vmap"})
            )
        },
    )
    compiler = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path))
    model = compiler.compile(provider.SquareSystem.build("Root"), target=fr.targets.jax)

    def evaluate(u):
        return model.continuous_fn(
            0.0, model.x.build(), model.xd.build(), u, model.p.default()
        ).y

    np.testing.assert_allclose(
        jax.jit(jax.grad(lambda u: jnp.sum(evaluate(u))))(jnp.array([1.0, 2.0, 3.0])),
        [4.0, 8.0, 12.0],
    )
    with pytest.raises(fr.ops.OperatorError, match="capability=jvp"):
        compiler.compile(
            provider.SquareJacobianSystem.build("Root"), target=fr.targets.jax
        )


@pytest.mark.parametrize("backend", ["numpy", "jax", "torch"])
def test_output_dtype_contract_and_boolean_outputs(
    tmp_path: Path, backend: str
) -> None:
    definition = fr.ops.OperatorDefinition(
        "test.positive",
        "1",
        (fr.ops.TensorSpec((3,)),),
        fr.ops.TensorSpec((3,), "Bool"),
        "elementwise x > 0",
    )
    fr.ops.register(
        definition,
        {
            backend: fr.ops.BackendImplementation(
                lambda _: lambda x: x > 0, "1", frozenset({"value", "jit"})
            )
        },
    )

    @fr.system
    def Root() -> None:
        x = fr.input("x", (3,))
        fr.export(y=fr.math.call(definition, x))

    target = {
        "numpy": fr.targets.numpy,
        "jax": fr.targets.jax,
        "torch": fr.targets.TorchTarget(dtype="float64"),
    }[backend]
    model = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path)).compile(
        Root.build("Root"), target=target
    )
    args = (
        0.0,
        model.x.build(),
        model.xd.build(),
        model.u.build({"Root::x": [-1.0, 0.0, 2.0]}),
        model.p.default(),
    )
    np.testing.assert_allclose(
        model.to_numpy(model.continuous_fn(*args).y), [0.0, 0.0, 1.0]
    )
    fr.ops._REGISTRY.clear()
    fr.ops.register(
        definition,
        {
            backend: fr.ops.BackendImplementation(
                lambda _: lambda x: x, "wrong", frozenset({"value", "jit"})
            )
        },
    )
    with pytest.raises(ValueError, match="incorrect shape/dtype"):
        wrong = fr.Compiler(fr.CompilerSpec(cache_policy="off")).compile(
            Root.build("Root"), target=target
        )
        wrong.continuous_fn(*args)


@pytest.mark.parametrize("backend", ["numpy", "jax", "torch", "casadi"])
def test_scalar_call_and_all_static_attribute_types(
    tmp_path: Path, backend: str
) -> None:
    definition = fr.ops.OperatorDefinition(
        "test.scalar",
        "1",
        (fr.ops.TensorSpec(()),),
        fr.ops.TensorSpec(()),
        "y = (-1 if negate else 1)*count*x; label has no numeric meaning",
        attributes={
            "count": fr.ops.AttributeSpec("int", minimum=1, maximum=3),
            "negate": fr.ops.AttributeSpec("bool", default=False),
            "label": fr.ops.AttributeSpec("str"),
        },
    )

    def factory(attributes):
        factor = int(attributes["count"]) * (-1 if attributes["negate"] else 1)
        return lambda x: factor * x

    fr.ops.register(
        definition,
        {
            backend: fr.ops.BackendImplementation(
                factory, "1", frozenset({"value", "jit"})
            )
        },
    )
    with pytest.raises(ValueError, match="Missing attribute"):
        fr.math.call(definition, 2.0)
    with pytest.raises(ValueError, match="bounds"):
        fr.math.call(definition, 2.0, count=4, label="unused")
    with pytest.raises(ValueError, match="input 0"):
        fr.math.call(definition, True, count=2, label="unused")

    @fr.system
    def Root() -> None:
        x = fr.input("x", (1,))
        fr.export(y=fr.math.call(definition, x, count=2, negate=True, label="named"))

    target = {
        "numpy": fr.targets.numpy,
        "jax": fr.targets.jax,
        "torch": fr.targets.TorchTarget(dtype="float64"),
        "casadi": fr.targets.casadi,
    }[backend]
    model = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path)).compile(
        Root.build("Root"), target=target
    )
    result = model.continuous_fn(
        0.0,
        model.x.build(),
        model.xd.build(),
        model.u.build({"Root::x": [3.0]}),
        model.p.default(),
    )
    np.testing.assert_allclose(model.to_numpy(result.y).reshape(-1), [-6.0])


def test_requested_derivative_order_is_checked(tmp_path: Path) -> None:
    fr.ops.register(
        provider.DEFINITION,
        {
            "casadi": fr.ops.BackendImplementation(
                provider.casadi_factory,
                "1",
                frozenset({"value", "symbolic_ad"}),
                max_derivative_order=0,
            )
        },
    )
    with pytest.raises(fr.ops.OperatorError, match="capability=derivative_order"):
        fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path)).compile(
            provider.SquareJacobianSystem.build("Root"), target=fr.targets.casadi
        )


@pytest.mark.parametrize("backend", ["numpy", "jax", "torch"])
def test_call_restores_boolean_inputs_from_flat_abi(
    tmp_path: Path, backend: str
) -> None:
    definition = fr.ops.OperatorDefinition(
        "test.boolean_input",
        "1",
        (fr.ops.TensorSpec((3,), "Bool"),),
        fr.ops.TensorSpec((3,), "Bool"),
        "elementwise logical negation of a boolean input",
    )
    fr.ops.register(
        definition,
        {
            backend: fr.ops.BackendImplementation(
                lambda _: lambda mask: ~mask, "1", frozenset({"value", "jit"})
            )
        },
    )

    @fr.system
    def Root() -> None:
        mask = fr.input("mask", (3,), dtype="Bool")
        fr.export(y=fr.math.call(definition, mask))

    target = {
        "numpy": fr.targets.numpy,
        "jax": fr.targets.jax,
        "torch": fr.targets.TorchTarget(dtype="float64"),
    }[backend]
    model = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path)).compile(
        Root.build("Root"), target=target
    )
    result = model.continuous_fn(
        0.0,
        model.x.build(),
        model.xd.build(),
        model.u.build({"Root::mask": [True, False, True]}),
        model.p.default(),
    )
    np.testing.assert_allclose(model.to_numpy(result.y), [0.0, 1.0, 0.0])


@pytest.mark.parametrize("backend", ["numpy", "jax", "torch"])
def test_scalar_literal_call_has_backend_float_input(
    tmp_path: Path, backend: str
) -> None:
    definition = fr.ops.OperatorDefinition(
        "test.literal",
        "1",
        (fr.ops.TensorSpec(()),),
        fr.ops.TensorSpec(()),
        "y=2*x, including numeric literal inputs",
    )
    fr.ops.register(
        definition,
        {
            backend: fr.ops.BackendImplementation(
                lambda _: lambda x: 2 * x, "1", frozenset({"value", "jit"})
            )
        },
    )

    @fr.system
    def Root() -> None:
        fr.export(y=fr.math.call(definition, 3))

    target = {
        "numpy": fr.targets.numpy,
        "jax": fr.targets.jax,
        "torch": fr.targets.TorchTarget(dtype="float64"),
    }[backend]
    model = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path)).compile(
        Root.build("Root"), target=target
    )
    result = model.continuous_fn(
        0.0, model.x.build(), model.xd.build(), model.u.build(), model.p.default()
    )
    np.testing.assert_allclose(model.to_numpy(result.y), [6.0])


@pytest.mark.parametrize("backend", ["numpy", "casadi"])
def test_pruned_operator_revision_does_not_invalidate_program(
    tmp_path: Path, backend: str
) -> None:
    @fr.block
    def Calculation() -> None:
        x = fr.input("x", (3,))
        fr.output("active", 2 * x)
        fr.output("unused", fr.math.call(provider.DEFINITION, x))

    @fr.system
    def Root() -> None:
        x = fr.input("x", (3,))
        calculation = Calculation("calculation")
        x >> calculation.x
        fr.export(y=calculation.active)

    compiler = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path))
    target = fr.targets.numpy if backend == "numpy" else fr.targets.casadi
    provider.register_provider("1")
    first = compiler.compile(Root.build("Root"), target=target)
    fr.ops._REGISTRY.clear()
    provider.register_provider("2")
    second = compiler.compile(Root.build("Root"), target=target)
    assert first.artifact.key == second.artifact.key
    assert second.artifact.cache_hit
    assert not first.inspect._operator_requirements
    assert not second.inspect._operator_requirements
