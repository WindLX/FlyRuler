"""用户算子通过公开声明、编译和产物入口验证。"""

import json
import os
import subprocess
import sys
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import fly_ruler_core as core
import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import operators as operator_providers
from fly_ruler_core import runtime, targets
from fly_ruler_core._core import operator_call
from fly_ruler_core.codegen.options import CompileOptions
from fly_ruler_core.model import operators as ops
from fly_ruler_core.operators import _registry as operator_registry


def test_registered_numpy_call_round_trip(tmp_path: Path) -> None:
    definition = ops.OperatorDefinition(
        id="test.operator.square",
        version="1",
        inputs=(ops.TensorSpec((3,)),),
        output=ops.TensorSpec((3,)),
        attributes={"scale": ops.AttributeSpec("float", default=2.0)},
        contract="y = scale * x**2",
    )
    operator_providers.register(
        definition,
        {
            "numpy": operator_providers.BackendImplementation(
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

    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                Root.build("Root"),
                context=core.OperationContext(store=tmp_path / "cache"),
            ),
            target=targets.numpy,
            context=core.OperationContext(store=tmp_path / "cache"),
        )
    )
    args = (
        0.0,
        model.x.build(),
        model.xd.build(),
        model.u.build({"Root::x": [1.0, 2.0, 3.0]}),
        model.p.default(),
    )
    np.testing.assert_allclose(model.continuous_fn(*args).y, [2.0, 8.0, 18.0])
    artifact = core.artifacts.save(model.target_program, output_dir=tmp_path / "saved")
    moved = artifact.rename(tmp_path / "relocated")
    recovered = core.artifacts.read_target(moved)
    assert recovered.description == model.target_program.description
    restored = runtime.bind(recovered)
    np.testing.assert_allclose(restored.continuous_fn(*args).y, [2.0, 8.0, 18.0])

    # A valid file closure can still describe a call that the plan never made.
    manifest_path = moved / "manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    requirement = manifest["metadata"]["operators"][0]
    for field, wrong in (
        ("path", "Root::different"),
        ("required", []),
        ("derivative_order", "0"),
    ):
        actual = requirement[field]
        requirement[field] = wrong
        manifest_path.write_text(json.dumps(manifest))
        with pytest.raises(ValueError, match="operator"):
            core.artifacts.read_target(moved)
        requirement[field] = actual
    assert (
        core.artifacts.read_program(moved).program_key == recovered.program.program_key
    )


EXAMPLE_DIR = Path(__file__).resolve().parents[2] / "examples" / "core"
sys.path.insert(0, str(EXAMPLE_DIR))
import operators as provider  # noqa: E402


@pytest.fixture(autouse=True)
def isolated_operator_registry(monkeypatch: pytest.MonkeyPatch) -> None:
    # Only test isolation changes the registry; applications register explicitly.
    monkeypatch.setattr(operator_registry, "_REGISTRY", {})


@pytest.mark.parametrize("backend", ["numpy", "jax", "casadi"])
def test_provider_compiles_caches_and_loads_each_backend(
    tmp_path: Path, backend: str
) -> None:
    pytest.importorskip(backend)
    provider.register_provider()
    target = {"numpy": targets.numpy, "jax": targets.jax, "casadi": targets.casadi}[
        backend
    ]
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(store=tmp_path / "cache"),
    )
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                provider.SquareSystem.build("Root"),
                settings=compiler_settings,
                context=compiler_context,
            ),
            target=target,
            options=compiler_options,
            context=compiler_context,
        )
    )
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
    artifact = core.artifacts.save(model.target_program, output_dir=tmp_path / "saved")
    description = core.artifacts.open(artifact).describe()
    requirements = description.requirements
    assert (
        requirements.generation.operators[0].specification.definition
        == provider.DEFINITION
    )
    if backend == "casadi":
        assert requirements.runtime.operators == ()
    else:
        call = requirements.runtime.operators[0]
        assert call.backend == backend and call.revision == "1"
        with pytest.raises(TypeError):
            call.specification.attributes["scale"] = 99.0
    assert json.loads(description.to_json()) == json.loads(
        core.artifacts.open(artifact)
        .file(core.artifacts.ArtifactFile.MODEL_INFO)
        .read_bytes()
    )
    restored = runtime.bind(artifact)
    np.testing.assert_allclose(
        restored.to_numpy(restored.continuous_fn(*args).y).reshape(-1), [2.5, 8.5, 18.5]
    )
    with patch(
        "fly_ruler_core.codegen.python.generator._PythonModuleGenerator.emit",
        side_effect=AssertionError("cache hit must not lower"),
    ):
        cached = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    provider.SquareSystem.build("Root"),
                    settings=compiler_settings,
                    context=compiler_context,
                ),
                target=target,
                options=compiler_options,
                context=compiler_context,
            )
        )
    assert cached.artifact is not None and cached.artifact.cache_hit
    schema = json.loads(provider.SquareSystem.build("Root").ir.to_json())
    graph = schema["blocks"]["Root.square"]["output_exprs"]["y"]
    assert any(
        node.get("call", {}).get("definition", {}).get("id") == provider.DEFINITION.id
        for node in graph["nodes"]
    )
    assert "factory" not in json.dumps(schema)
    assert restored.target_program.description.operator_requirements[0].revision == "1"


@pytest.mark.parametrize("backend", ["jax", "casadi"])
def test_system_jacobian_uses_provider_derivative(tmp_path: Path, backend: str) -> None:
    pytest.importorskip(backend)
    provider.register_provider()
    target = {"jax": targets.jax, "casadi": targets.casadi}[backend]
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                provider.SquareJacobianSystem.build("Root"),
                context=core.OperationContext(store=tmp_path),
            ),
            target=target,
            context=core.OperationContext(store=tmp_path),
        )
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
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                provider.SquareSystem.build("Root"),
                context=core.OperationContext(store=tmp_path),
            ),
            target=targets.jax,
            context=core.OperationContext(store=tmp_path),
        )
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
    artifact = core.artifacts.save(model.target_program, output_dir=tmp_path / "saved")
    restored = runtime.bind(artifact)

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
    from fly_ruler_core.codegen.options import CasadiOptions

    provider.register_provider()
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(dt=0.037, integrator="rk4")
        if backend == "casadi"
        else core.ModelSettings(),
        core.CompileOptions(prune_unused=False, casadi=CasadiOptions(block_mode="mx"))
        if backend == "casadi"
        else core.CompileOptions(),
        core.OperationContext(store=tmp_path / "cache"),
    )
    target = {
        "numpy": targets.numpy,
        "jax": targets.jax,
        "casadi": targets.casadi,
        "native": targets.NativeTarget(build=targets.NativeBuildOptions()),
    }[backend]
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                provider.SquareSystem.build("Root"),
                settings=compiler_settings,
                context=compiler_context,
            ),
            target=target,
            options=compiler_options,
            context=compiler_context,
        )
    )
    artifact = core.artifacts.save(model.target_program, output_dir=tmp_path / "saved")
    code = """
from fly_ruler_core import runtime
from fly_ruler_core import targets
from fly_ruler_core.model import operators as ops
from fly_ruler_core import operators as operator_providers
from fly_ruler_core.operators import _registry as operator_registry

import sys, json
import fly_ruler_core as core
from fly_ruler_core import api as fr
import numpy as np

mode, backend, path = sys.argv[1:]
if mode == "missing":
    import importlib.util
    assert importlib.util.find_spec("operators") is None
program = core.artifacts.read_program(path)
if mode == "missing":
    try:
        core.compiler.compile(program, target=targets.numpy)
    except ops.OperatorError:
        pass
    else:
        raise AssertionError("recompilation accepted an absent operator provider")
if mode != "missing":
    import operators

    operators.register_provider("2" if mode == "revision" else "1")
if mode == "version":
    from dataclasses import replace

    # Only a different semantic version is available in this process.
    operator_registry._REGISTRY.clear()
    operator_providers.register(
        replace(operators.DEFINITION, version="2"),
        {
            "numpy": operator_providers.BackendImplementation(
                operators.numpy_factory, "1"
            )
        },
    )
target = {
    "numpy": targets.numpy,
    "jax": targets.jax,
    "casadi": targets.casadi,
    "native": targets.NativeTarget(),
}[backend]
try:
    model = runtime.bind(path)
except ops.OperatorError as error:
    print(
        json.dumps(
            {
                "id": error.operator_id,
                "path": error.path,
                "capability": error.capability,
            }
        )
    )
    sys.exit(3)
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
if backend == "jax":
    import jax, jax.numpy as jnp

    f = lambda u: model.continuous_fn(0.0, args[1], args[2], u, args[4]).y
    np.testing.assert_allclose(
        jax.jvp(f, (jnp.array([1.0, 2.0, 3.0]),), (jnp.ones(3),))[1], [4.0, 8.0, 12.0]
    )
if backend == "casadi" and mode == "missing":
    import shutil
    import subprocess
    from pathlib import Path
    from fly_ruler_core.codegen.python.analysis import _analyze_plan

    saved_target = model.target_program
    assert saved_target.description.prune_unused is False
    assert saved_target.program.settings == core.ModelSettings(
        dt=0.037, integrator="rk4"
    )
    try:
        _analyze_plan(saved_target.program.plan, "casadi", prune_unused=False)
    except ops.OperatorError:
        pass
    else:
        raise AssertionError(
            "the default analysis resolver accepted an absent provider"
        )
    requirements = saved_target.description.operator_requirements
    assert requirements
    analysis = _analyze_plan(
        saved_target.program.plan, "casadi", prune_unused=False,
        operator_requirements=requirements,
    )
    assert analysis.operator_requirements == requirements
    directory = Path(path).parent
    export_cache = directory / "export-cache"
    first = core.projects.export(
        saved_target, target=targets.CppTarget(project_name="operators"),
        output_dir=directory / "exported",
        context=core.OperationContext(store=export_cache),
    )
    # Damage an actual cached build input, not a removed upstream cache layout.
    cached = next(
        core.artifacts.open(manifest)
        for manifest in export_cache.rglob("manifest.json")
        if core.artifacts.open(manifest).kind == "source-project"
    )
    role = core.artifacts.ArtifactFile.CMAKE_PROJECT
    cached.file(role).write_text("damaged project build input")
    try:
        cached.file(role)
    except ValueError:
        pass
    else:
        raise AssertionError("the damaged build input was accepted")
    project = core.projects.export(
        saved_target, target=targets.CppTarget(project_name="operators"),
        output_dir=directory / "repaired",
        context=core.OperationContext(store=export_cache, cache="refresh"),
    )
    relocated = directory / "relocated-project"
    project.output_dir.rename(relocated)
    shutil.rmtree(first.output_dir)
    shutil.rmtree(export_cache)
    shutil.rmtree(directory / "cache")
    (relocated / "examples/smoke.cpp").write_text(r'''
#include "MODEL_HEADER"
using Model = MODEL_TYPE;
#include <array>
#include <iostream>
int main() {
    Model model;
    std::array<double, Model::N_X> x{}, dx{};
    std::array<double, Model::N_XD> xd{}, nextd{};
    std::array<double, Model::N_U> u{1., 2., 3.};
    std::array<double, Model::N_P> p{};
    std::array<double, Model::N_Y> y{};
    std::array<double, Model::N_E> effects{};
    model.continuous(0., x, xd, u, p, dx, nextd, y, effects);
    for (double value : y) std::cout << value << " ";
}
'''.replace('MODEL_HEADER', project.description.cpp.header)
        .replace('MODEL_TYPE', project.description.cpp.model_type))
    build = relocated / "build"
    subprocess.run(["cmake", "-S", str(relocated), "-B", str(build)], check=True)
    subprocess.run(["cmake", "--build", str(build)], check=True)
    executed = subprocess.run(
        [str(build / project.description.smoke_target)],
        check=True, capture_output=True, text=True
    )
    np.testing.assert_allclose(
        [float(value) for value in executed.stdout.split()], [2.5, 8.5, 18.5]
    )
    assert "operators" not in sys.modules

print("loaded")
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
            [sys.executable, "-c", code, mode, backend, str(artifact)],
            env=env | ({"PYTHONPATH": ""} if mode == "missing" else {}),
            cwd=tmp_path,
            capture_output=True,
            text=True,
            timeout=60,
        )
        effective_capability = None if backend in ("casadi", "native") else capability
        assert run.returncode == (0 if effective_capability is None else 3), (
            run.stdout + run.stderr
        )
        if effective_capability:
            error = json.loads(run.stdout)
            assert error["id"] == provider.DEFINITION.id
            assert error["path"] == "Root.square::y"
            assert error["capability"] == effective_capability


def test_registration_conflicts_and_declaration_validation() -> None:
    provider.register_provider()
    provider.register_provider()  # An identical explicit registration is idempotent.
    with pytest.raises(ValueError, match="Conflicting"):
        provider.register_provider("2")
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
            ops.TensorSpec(shape)
    with pytest.raises(ValueError):
        ops.AttributeSpec("float", default=float("nan"))
    with pytest.raises(ValueError):
        ops.AttributeSpec("int", default=3, maximum=2)
    # Rust checks the same persisted attributes independently of the Python wrapper.
    schema = ops._call_schema(provider.DEFINITION, {})
    schema["attributes"]["scale"] = "not a number"
    with pytest.raises(ValueError, match="attribute scale"):
        operator_call(json.dumps(schema), np.ones(3))
    with pytest.raises(TypeError, match="an OperatorDefinition"):
        fr.math.call(lambda x: x, np.ones(3))


def test_missing_backend_jvp_and_codegen_capabilities(tmp_path: Path) -> None:
    definition = provider.DEFINITION
    operator_providers.register(
        definition,
        {
            "numpy": operator_providers.BackendImplementation(
                provider.numpy_factory, "1"
            )
        },
    )
    with pytest.raises(ops.OperatorError, match="backend=casadi capability=value"):
        runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(provider.SquareSystem.build("Root")),
                target=targets.casadi,
            )
        )
    operator_registry._REGISTRY.clear()
    operator_providers.register(
        definition,
        {
            "jax": operator_providers.BackendImplementation(
                provider.jax_factory, "1", frozenset({"value", "jit", "vjp"})
            )
        },
    )
    with pytest.raises(ops.OperatorError, match="capability=jvp"):
        runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(provider.SquareJacobianSystem.build("Root")),
                target=targets.jax,
            )
        )
    operator_registry._REGISTRY.clear()
    operator_providers.register(
        definition,
        {
            "casadi": operator_providers.BackendImplementation(
                provider.casadi_factory, "1", frozenset({"value", "symbolic_ad"})
            )
        },
    )
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(provider.SquareSystem.build("Root")),
            target=targets.casadi,
        )
    )
    with pytest.raises(ops.OperatorError, match="capability=codegen"):
        runtime.bind(
            core.compiler.compile(
                model.program,
                target=targets.NativeTarget(),
                options=CompileOptions(
                    prune_unused=model.target_program.description.prune_unused
                ),
            )
        )
    with pytest.raises(ops.OperatorError, match="capability=codegen"):
        core.projects.export(
            model.program,
            target=targets.CppTarget(),
            output_dir=tmp_path / "project",
        )


def test_call_identity_preserved_in_synthetic_outputs_and_cse(tmp_path: Path) -> None:
    evaluations = []

    def factory(attributes):
        value = provider.numpy_factory(attributes)

        def evaluate(x):
            evaluations.append(x)
            return value(x)

        return evaluate

    operator_providers.register(
        provider.DEFINITION,
        {"numpy": operator_providers.BackendImplementation(factory, "1")},
    )

    @fr.system
    def Direct() -> None:
        x = fr.input("x", (3,))
        a = fr.math.call(provider.DEFINITION, x, scale=2.0)
        b = fr.math.call(provider.DEFINITION, x, scale=3.0)
        fr.export(y=a + b + a)

    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                Direct.build("Root"), context=core.OperationContext(store=tmp_path)
            ),
            target=targets.numpy,
            context=core.OperationContext(store=tmp_path),
        )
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
    assert json.loads(model.program.plan._operator_calls_json())


@pytest.mark.parametrize("backend", ["numpy", "jax", "casadi", "native"])
def test_matrix_multi_input_row_major_values(tmp_path: Path, backend: str) -> None:
    definition = ops.OperatorDefinition(
        "test.affine_matrix",
        "1",
        (ops.TensorSpec((2, 3)), ops.TensorSpec((3,)), ops.TensorSpec((2,))),
        ops.TensorSpec((2,)),
        "y = A @ x + b; every input is differentiable",
    )
    operator_providers.register(
        definition,
        {
            "numpy": operator_providers.BackendImplementation(
                lambda _: lambda A, x, b: A @ x + b, "1"
            ),
            "jax": operator_providers.BackendImplementation(
                lambda _: lambda A, x, b: A @ x + b,
                "1",
                frozenset({"value", "jit", "jvp", "vjp", "vmap"}),
            ),
            "casadi": operator_providers.BackendImplementation(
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
        "numpy": targets.numpy,
        "jax": targets.jax,
        "casadi": targets.casadi,
        "native": targets.NativeTarget(),
    }[backend]
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(store=tmp_path),
    )
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                Matrix.build("Root"),
                settings=compiler_settings,
                context=compiler_context,
            ),
            target=target,
            options=compiler_options,
            context=compiler_context,
        )
    )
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

    definition = ops.OperatorDefinition(
        "test.spd_solve",
        "1",
        (ops.TensorSpec((3, 3)), ops.TensorSpec((3,))),
        ops.TensorSpec((3,)),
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

    operator_providers.register(
        definition,
        {
            "jax": operator_providers.BackendImplementation(
                factory, "1", frozenset({"value", "jvp", "vjp", "jit", "vmap"})
            )
        },
    )

    @fr.system
    def Solve() -> None:
        A = fr.input("A", (3, 3))
        b = fr.input("b", (3,))
        fr.export(z=fr.math.call(definition, A, b))

    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                Solve.build("Root"), context=core.OperationContext(store=tmp_path)
            ),
            target=targets.jax,
            context=core.OperationContext(store=tmp_path),
        )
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
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(store=tmp_path / "cache"),
    )
    target = {
        "numpy": targets.numpy,
        "casadi": targets.casadi,
        "native": targets.NativeTarget(),
    }[backend]
    old = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                provider.SquareSystem.build("Root"),
                settings=compiler_settings,
                context=compiler_context,
            ),
            target=target,
            options=compiler_options,
            context=compiler_context,
        )
    )
    saved = core.artifacts.save(old.target_program, output_dir=tmp_path / "old")
    old_identity = old.artifact.key
    # Simulates the registry in a newly started process, without a public overwrite API.
    operator_registry._REGISTRY.clear()
    provider.register_provider("2")
    new = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                provider.SquareSystem.build("Root"),
                settings=compiler_settings,
                context=compiler_context,
            ),
            target=target,
            options=compiler_options,
            context=compiler_context,
        )
    )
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
    if backend == "numpy":
        with pytest.raises(ops.OperatorError, match="capability=revision"):
            runtime.bind(saved)
    else:
        persisted = runtime.bind(saved)
        result = persisted.continuous_fn(0.0, [], [], [1.0, 2.0, 3.0], [])
        np.testing.assert_allclose(
            persisted.to_numpy(result.y).reshape(-1), [2.5, 8.5, 18.5]
        )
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
    again = core.artifacts.save(old.target_program, output_dir=tmp_path / "old-again")
    assert (
        core.artifacts.read_target(again).description.operator_requirements[0].revision
        == "1"
    )
    unrelated = replace(provider.DEFINITION, id="test.unrelated")
    operator_providers.register(
        unrelated,
        {
            "numpy": operator_providers.BackendImplementation(
                provider.numpy_factory, "5"
            )
        },
    )
    warm = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                provider.SquareSystem.build("Root"),
                settings=compiler_settings,
                context=compiler_context,
            ),
            target=target,
            options=compiler_options,
            context=compiler_context,
        )
    )
    assert warm.artifact.key == new.artifact.key and warm.artifact.cache_hit


@pytest.mark.parametrize("backend", ["numpy", "jax", "casadi"])
def test_output_shape_contract_is_checked(tmp_path: Path, backend: str) -> None:
    factory = {
        "numpy": provider.numpy_factory,
        "jax": provider.jax_factory,
        "casadi": provider.casadi_factory,
    }[backend]

    def bad_factory(attributes):
        function = factory(attributes)
        return lambda x: function(x)[:2]

    operator_providers.register(
        provider.DEFINITION,
        {
            backend: operator_providers.BackendImplementation(
                bad_factory, "bad", frozenset({"value", "jit"})
            )
        },
    )
    target = {"numpy": targets.numpy, "jax": targets.jax, "casadi": targets.casadi}[
        backend
    ]
    with pytest.raises(ValueError, match="Operator.*(shape|expected)"):
        model = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    provider.SquareSystem.build("Root"),
                    context=core.OperationContext(store=tmp_path),
                ),
                target=target,
                context=core.OperationContext(store=tmp_path),
            )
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
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(store=tmp_path / "cache"),
    )
    source = provider.SquareSystem.build("Root")
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                source, settings=compiler_settings, context=compiler_context
            ),
            target=targets.casadi,
            options=compiler_options,
            context=compiler_context,
        )
    )
    for target, name in [
        (targets.CppTarget(project_name="operators"), "cpp"),
        (
            targets.Px4Target(project_name="operators", module_name="operators"),
            "px4",
        ),
    ]:
        project = core.projects.export(
            model.target_program,
            target=target,
            output_dir=tmp_path / name,
            context=compiler_context,
        )
        assert project.artifact is not None
        assert project.artifact.file(
            core.artifacts.ArtifactFile.GENERATED_C_SOURCE
        ).is_file()
    batch = runtime.bind(
        core.compiler.compile(
            model.program,
            target=targets.NativeBatchTarget(
                batch_size=4, build=targets.NativeBuildOptions()
            ),
            context=compiler_context,
            options=CompileOptions(
                prune_unused=model.target_program.description.prune_unused
            ),
        )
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
    bundle = core.artifacts.save(batch.target_program, output_dir=tmp_path / "batch")
    restored = runtime.bind(bundle)
    np.testing.assert_allclose(
        restored.continuous_fn(*args).y, batch.continuous_fn(*args).y
    )


def test_pruned_call_does_not_require_dead_backend(tmp_path: Path) -> None:
    operator_providers.register(
        provider.DEFINITION,
        {
            "numpy": operator_providers.BackendImplementation(
                provider.numpy_factory, "1"
            )
        },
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

    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(prune_unused=True),
        core.OperationContext(store=tmp_path / "cache"),
    )
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                Root.build("Root"), settings=compiler_settings, context=compiler_context
            ),
            target=targets.casadi,
            options=compiler_options,
            context=compiler_context,
        )
    )
    bundle = core.artifacts.save(model.target_program, output_dir=tmp_path / "saved")
    operator_registry._REGISTRY.clear()
    restored = runtime.bind(bundle)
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
    operator_providers.register(
        provider.DEFINITION,
        {
            "numpy": operator_providers.BackendImplementation(
                provider.numpy_factory, "1"
            )
        },
    )
    with pytest.raises(ops.OperatorError, match="Root.mixed::dead"):
        runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(Root.build("Root")),
                target=targets.casadi,
                options=core.CompileOptions(prune_unused=False),
            )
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

    operator_providers.register(
        provider.DEFINITION,
        {
            "jax": operator_providers.BackendImplementation(
                factory, "1", frozenset({"value", "jit", "vjp", "vmap"})
            )
        },
    )
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(store=tmp_path),
    )
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                provider.SquareSystem.build("Root"),
                settings=compiler_settings,
                context=compiler_context,
            ),
            target=targets.jax,
            options=compiler_options,
            context=compiler_context,
        )
    )

    def evaluate(u):
        return model.continuous_fn(
            0.0, model.x.build(), model.xd.build(), u, model.p.default()
        ).y

    np.testing.assert_allclose(
        jax.jit(jax.grad(lambda u: jnp.sum(evaluate(u))))(jnp.array([1.0, 2.0, 3.0])),
        [4.0, 8.0, 12.0],
    )
    with pytest.raises(ops.OperatorError, match="capability=jvp"):
        runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    provider.SquareJacobianSystem.build("Root"),
                    settings=compiler_settings,
                    context=compiler_context,
                ),
                target=targets.jax,
                options=compiler_options,
                context=compiler_context,
            )
        )


@pytest.mark.parametrize("backend", ["numpy", "jax"])
def test_output_dtype_contract_and_boolean_outputs(
    tmp_path: Path, backend: str
) -> None:
    definition = ops.OperatorDefinition(
        "test.positive",
        "1",
        (ops.TensorSpec((3,)),),
        ops.TensorSpec((3,), "Bool"),
        "elementwise x > 0",
    )
    operator_providers.register(
        definition,
        {
            backend: operator_providers.BackendImplementation(
                lambda _: lambda x: x > 0, "1", frozenset({"value", "jit"})
            )
        },
    )

    @fr.system
    def Root() -> None:
        x = fr.input("x", (3,))
        fr.export(y=fr.math.call(definition, x))

    target = {"numpy": targets.numpy, "jax": targets.jax}[backend]
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                Root.build("Root"), context=core.OperationContext(store=tmp_path)
            ),
            target=target,
            context=core.OperationContext(store=tmp_path),
        )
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
    operator_registry._REGISTRY.clear()
    operator_providers.register(
        definition,
        {
            backend: operator_providers.BackendImplementation(
                lambda _: lambda x: x, "wrong", frozenset({"value", "jit"})
            )
        },
    )
    with pytest.raises(ValueError, match="incorrect shape/dtype"):
        wrong = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(Root.build("Root")),
                target=target,
            )
        )
        wrong.continuous_fn(*args)


@pytest.mark.parametrize("backend", ["numpy", "jax", "casadi"])
def test_scalar_call_and_all_static_attribute_types(
    tmp_path: Path, backend: str
) -> None:
    definition = ops.OperatorDefinition(
        "test.scalar",
        "1",
        (ops.TensorSpec(()),),
        ops.TensorSpec(()),
        "y = (-1 if negate else 1)*count*x; label has no numeric meaning",
        attributes={
            "count": ops.AttributeSpec("int", minimum=1, maximum=3),
            "negate": ops.AttributeSpec("bool", default=False),
            "label": ops.AttributeSpec("str"),
        },
    )

    def factory(attributes):
        factor = int(attributes["count"]) * (-1 if attributes["negate"] else 1)
        return lambda x: factor * x

    operator_providers.register(
        definition,
        {
            backend: operator_providers.BackendImplementation(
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

    target = {"numpy": targets.numpy, "jax": targets.jax, "casadi": targets.casadi}[
        backend
    ]
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                Root.build("Root"), context=core.OperationContext(store=tmp_path)
            ),
            target=target,
            context=core.OperationContext(store=tmp_path),
        )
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
    operator_providers.register(
        provider.DEFINITION,
        {
            "casadi": operator_providers.BackendImplementation(
                provider.casadi_factory,
                "1",
                frozenset({"value", "symbolic_ad"}),
                max_derivative_order=0,
            )
        },
    )
    with pytest.raises(ops.OperatorError, match="capability=derivative_order"):
        runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    provider.SquareJacobianSystem.build("Root"),
                    context=core.OperationContext(store=tmp_path),
                ),
                target=targets.casadi,
                context=core.OperationContext(store=tmp_path),
            )
        )


@pytest.mark.parametrize("backend", ["numpy", "jax"])
def test_call_restores_boolean_inputs_from_flat_abi(
    tmp_path: Path, backend: str
) -> None:
    definition = ops.OperatorDefinition(
        "test.boolean_input",
        "1",
        (ops.TensorSpec((3,), "Bool"),),
        ops.TensorSpec((3,), "Bool"),
        "elementwise logical negation of a boolean input",
    )
    operator_providers.register(
        definition,
        {
            backend: operator_providers.BackendImplementation(
                lambda _: lambda mask: ~mask, "1", frozenset({"value", "jit"})
            )
        },
    )

    @fr.system
    def Root() -> None:
        mask = fr.input("mask", (3,), dtype="Bool")
        fr.export(y=fr.math.call(definition, mask))

    target = {"numpy": targets.numpy, "jax": targets.jax}[backend]
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                Root.build("Root"), context=core.OperationContext(store=tmp_path)
            ),
            target=target,
            context=core.OperationContext(store=tmp_path),
        )
    )
    result = model.continuous_fn(
        0.0,
        model.x.build(),
        model.xd.build(),
        model.u.build({"Root::mask": [True, False, True]}),
        model.p.default(),
    )
    np.testing.assert_allclose(model.to_numpy(result.y), [0.0, 1.0, 0.0])


@pytest.mark.parametrize("backend", ["numpy", "jax"])
def test_scalar_literal_call_has_backend_float_input(
    tmp_path: Path, backend: str
) -> None:
    definition = ops.OperatorDefinition(
        "test.literal",
        "1",
        (ops.TensorSpec(()),),
        ops.TensorSpec(()),
        "y=2*x, including numeric literal inputs",
    )
    operator_providers.register(
        definition,
        {
            backend: operator_providers.BackendImplementation(
                lambda _: lambda x: 2 * x, "1", frozenset({"value", "jit"})
            )
        },
    )

    @fr.system
    def Root() -> None:
        fr.export(y=fr.math.call(definition, 3))

    target = {"numpy": targets.numpy, "jax": targets.jax}[backend]
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                Root.build("Root"), context=core.OperationContext(store=tmp_path)
            ),
            target=target,
            context=core.OperationContext(store=tmp_path),
        )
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

    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(store=tmp_path),
    )
    target = targets.numpy if backend == "numpy" else targets.casadi
    provider.register_provider("1")
    first = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                Root.build("Root"), settings=compiler_settings, context=compiler_context
            ),
            target=target,
            options=compiler_options,
            context=compiler_context,
        )
    )
    operator_registry._REGISTRY.clear()
    provider.register_provider("2")
    second = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                Root.build("Root"), settings=compiler_settings, context=compiler_context
            ),
            target=target,
            options=compiler_options,
            context=compiler_context,
        )
    )
    assert first.artifact.key == second.artifact.key
    assert second.artifact.cache_hit
    assert not first.target_program.description.operator_requirements
    assert not second.target_program.description.operator_requirements


@pytest.mark.parametrize("kind", ["resource", "literal"])
def test_saved_operator_graph_requires_provider_when_project_must_lower_again(
    tmp_path: Path, kind: str
) -> None:
    from fly_ruler_core.codegen.python.analysis import _analyze_plan

    provider.register_provider()

    @fr.block
    def Calculation() -> None:
        x = fr.input("x", (3,))
        value = fr.math.call(provider.DEFINITION, x)
        if kind == "resource":
            offset = fr.resource.interpolator("offset", [[0.0, 1.0]], [0.0, 1.0])(x[0])
        else:
            offset = x + np.array([0.25, 0.5, 0.75])
        fr.output("y", value + offset)

    @fr.system
    def System() -> None:
        x = fr.input("x", (3,))
        calculation = Calculation("calculation")
        x >> calculation.x
        fr.export(y=calculation.y)

    program = core.compiler.prepare(System.build("NeedsLowering"))
    analysis = _analyze_plan(program.plan, "casadi")
    if kind == "resource":
        assert analysis.resources.specs
    else:
        assert not analysis.resources.specs
        assert any(value["size"] for value in analysis.assets.literals.values())
    generated = core.compiler.compile(program, target=targets.casadi)
    saved = core.artifacts.save(generated, output_dir=tmp_path / "saved")
    operator_registry._REGISTRY.clear()
    closed = runtime.bind(saved).target_program
    with pytest.raises(ops.OperatorError, match="capability=definition"):
        core.projects.export(
            closed, target=targets.CppTarget(), output_dir=tmp_path / "missing-provider"
        )
    provider.register_provider()
    project = core.projects.export(
        closed, target=targets.CppTarget(), output_dir=tmp_path / "with-provider"
    )
    assert project.artifact.file(
        core.artifacts.ArtifactFile.GENERATED_C_SOURCE
    ).is_file()
    assert project.artifact.file(
        core.artifacts.ArtifactFile.NATIVE_RESOURCE_DESCRIPTION
    ).is_file()


def _state_equation_call_program(backend: str, phase: str):
    definition = ops.OperatorDefinition(
        "regression.dynamics.double",
        "1",
        (ops.TensorSpec(()),),
        ops.TensorSpec(()),
        "y=2*x",
    )
    dead = ops.OperatorDefinition(
        "regression.dynamics.dead",
        "1",
        (ops.TensorSpec(()),),
        ops.TensorSpec(()),
        "unused output",
    )
    operator_providers.register(
        definition,
        {
            backend: operator_providers.BackendImplementation(
                lambda _: lambda x: 2 * x,
                "1",
                frozenset({"value", "symbolic_ad", "codegen"})
                if backend == "casadi"
                else frozenset({"value", "jit"})
                if backend == "jax"
                else frozenset({"value"}),
            )
        },
    )
    # The discarded output has no implementation for the selected backend.
    other = "casadi" if backend == "numpy" else "numpy"
    operator_providers.register(
        dead,
        {other: operator_providers.BackendImplementation(lambda _: lambda x: x, "1")},
    )

    @fr.block
    def Plant() -> None:
        u = fr.input("u", 1)
        value = fr.math.call(definition, u)
        if phase == "next_step":
            state = fr.dstate("state", 1)
            fr.next_step({state: value})
        else:
            state = fr.state("state", 1)
            fr.dynamics({state: value if phase == "dynamics" else 0.0 * u})
            if phase == "constraint":
                fr.constrain({state: value})
        fr.output("y", state)
        fr.output("unused", fr.math.call(dead, u))

    @fr.system
    def System() -> None:
        u = fr.input("u", 1)
        plant = Plant("plant")
        u >> plant.u
        fr.export(y=plant.y)

    return core.compiler.prepare(
        System.build("Root"), settings=core.ModelSettings(dt=0.125)
    )


@pytest.mark.parametrize("backend", ["numpy", "casadi", "jax"])
@pytest.mark.parametrize("phase", ["dynamics", "next_step", "constraint"])
def test_state_equation_call_survives_pruning_without_dead_provider(
    tmp_path: Path, backend: str, phase: str
) -> None:
    target = {"numpy": targets.numpy, "casadi": targets.casadi, "jax": targets.jax}[
        backend
    ]
    generated = core.compiler.compile(
        _state_equation_call_program(backend, phase), target=target
    )
    saved = core.artifacts.save(generated, output_dir=tmp_path / "saved")
    for model in (runtime.bind(generated), runtime.bind(saved)):
        args = (
            0.0,
            model.x.build(),
            model.xd.build(),
            model.u.build({"Root::u": [3.0]}),
            model.p.default(),
        )
        continuous = model.continuous_fn(*args)
        result = model.discrete_fn(*args)
        if phase == "dynamics":
            np.testing.assert_allclose(model.to_numpy(continuous.xdot).ravel(), [6.0])
            np.testing.assert_allclose(model.to_numpy(result.x_next).ravel(), [0.75])
            np.testing.assert_allclose(model.to_numpy(result.y).ravel(), [0.75])
        elif phase == "next_step":
            np.testing.assert_allclose(
                model.to_numpy(continuous.xd_next).ravel(), [6.0]
            )
            np.testing.assert_allclose(model.to_numpy(result.xd_next).ravel(), [6.0])
            np.testing.assert_allclose(model.to_numpy(result.y).ravel(), [0.0])
        else:
            np.testing.assert_allclose(
                model.to_numpy(model.constrain_fn(*args)).ravel(), [6.0]
            )
            np.testing.assert_allclose(model.to_numpy(result.x_next).ravel(), [6.0])
            np.testing.assert_allclose(model.to_numpy(result.y).ravel(), [6.0])


def test_dynamics_call_native_and_cpp_execute_without_dead_provider(
    tmp_path: Path,
) -> None:
    from fly_ruler_core import projects

    program = _state_equation_call_program("casadi", "dynamics")
    model = runtime.bind(core.compiler.compile(program, target=targets.NativeTarget()))
    args = (
        0.0,
        model.x.build(),
        model.xd.build(),
        model.u.build({"Root::u": [3.0]}),
        model.p.default(),
    )
    np.testing.assert_allclose(model.continuous_fn(*args).xdot, [6.0])
    np.testing.assert_allclose(model.discrete_fn(*args).x_next, [0.75])
    project = projects.export(
        program, target=targets.CppTarget(), output_dir=tmp_path / "project"
    )
    (project.output_dir / "examples" / "smoke.cpp").write_text(
        """
#include "MODEL_HEADER"
using Model = MODEL_TYPE;
#include <array>
#include <iostream>
int main() {
    Model model;
    std::array<double, Model::N_X> x{}, xn{};
    std::array<double, Model::N_XD> xd{}, xdn{};
    std::array<double, Model::N_U> u{3};
    std::array<double, Model::N_P> p{};
    std::array<double, Model::N_Y> y{};
    std::array<double, Model::N_E> effects{};
    model.discrete(0, x, xd, u, p, xn, xdn, y, effects);
    std::cout << xn[0] << " " << y[0];
}
""".replace("MODEL_HEADER", project.description.cpp.header).replace(
            "MODEL_TYPE", project.description.cpp.model_type
        )
    )
    build = tmp_path / "build"
    subprocess.run(
        ["cmake", "-S", str(project.output_dir), "-B", str(build)],
        check=True,
        capture_output=True,
    )
    subprocess.run(["cmake", "--build", str(build)], check=True, capture_output=True)
    result = subprocess.run(
        [str(build / project.description.smoke_target)],
        check=True,
        capture_output=True,
        text=True,
    )
    np.testing.assert_allclose(
        [float(value) for value in result.stdout.split()], [0.75, 0.75]
    )


def test_declaration_and_model_round_trip_without_provider(tmp_path: Path) -> None:
    # A contract is enough to construct and persist the mathematical program.
    declaration = provider.SquareSystem.build("Root")
    context = core.OperationContext(store=tmp_path / "cache")
    program = core.compiler.prepare(declaration, context=context)
    saved = core.artifacts.save(program, output_dir=tmp_path / "model")
    restored = core.artifacts.read_program(saved)
    calls = json.loads(restored.plan._operator_calls_json(prune_unused=True))
    assert calls[0]["specification"]["definition"] == provider.DEFINITION._schema()
    assert calls[0]["specification"]["attributes"] == {"scale": 2.0, "bias": 0.5}
    assert restored.program_key == program.program_key
    with pytest.raises(ops.OperatorError, match="capability=definition"):
        core.compiler.compile(restored, target=targets.numpy, context=context)
    # Registration belongs to generation, and does not require rebuilding the model.
    provider.register_provider()
    target = core.compiler.compile(restored, target=targets.numpy, context=context)
    first = runtime.bind(target)
    second = runtime.bind(target)
    first_u = first.u.build({"Root::x": [1.0, 2.0, 3.0]})
    second_u = second.u.build({"Root::x": [2.0, 3.0, 4.0]})
    first_u[0] = 5.0
    operator_registry._REGISTRY.clear()
    np.testing.assert_allclose(
        first.continuous_fn(0.0, [], [], first_u, []).y, [50.5, 8.5, 18.5]
    )
    np.testing.assert_allclose(
        second.continuous_fn(0.0, [], [], second_u, []).y, [8.5, 18.5, 32.5]
    )
    with pytest.raises(ops.OperatorError, match="capability=definition"):
        runtime.bind(target)
